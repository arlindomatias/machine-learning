"""Freeze CID identity properties for a local assay overlap audit."""

import csv
import io
import json
import logging
import os
import re
import time
from fcntl import LOCK_EX, flock
from hashlib import sha256
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from phase2_io import freeze, frozen_inputs, json_bytes, read_json, rule_log, utc_now, write_json
from pubchem_identity import (
    PROPERTIES, TRANSIENT, TransientResponse, parse_identity_response, read_response, retry_after,
)


ASSAY_FIELDS = (
    "PUBCHEM_RESULT_TAG", "PUBCHEM_SID", "PUBCHEM_CID", "PUBCHEM_EXT_DATASOURCE_SMILES",
)
CID_PATTERN = re.compile(r"[1-9][0-9]*")
SOURCE_FIELDS = ("CID", *PROPERTIES)


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def verified_bytes(path, expected):
    content = Path(path).read_bytes()
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"Frozen input hash mismatch: {path}")
    return content


def project_table(content, fields, *, delimiter="\t"):
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""),
                        delimiter=delimiter, strict=True)
    header = next(reader, [])
    if len(set(header)) != len(header) or not set(fields) <= set(header):
        raise ValueError("Missing or repeated input column")
    positions = [header.index(field) for field in fields]
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"Wrong number of fields at input line {reader.line_num}")
        yield tuple(row[position] for position in positions)


def assay_rows(path, settings):
    content = verified_bytes(path, settings["hashes"]["assay"])
    records = [row for row in project_table(content, ASSAY_FIELDS, delimiter=",")
               if row[0] not in {"RESULT_TYPE", "RESULT_DESCR"}]
    tags, sids, cids = (set(column) for column in zip(*(row[:3] for row in records), strict=True))
    expected_sids, expected_cids = settings["expected_sids"], settings["expected_cids"]
    if (len(records) != expected_sids or len(tags) != expected_sids or len(sids) != expected_sids
            or len(cids) != expected_cids
            or any(not CID_PATTERN.fullmatch(value) for value in tags | sids | cids)):
        raise ValueError("Frozen assay identifier coverage differs from the audit contract")
    return records


def select_cached(snapshot, manifest_hash, cids):
    verified_bytes(snapshot / "frozen_source_manifest.tsv", manifest_hash)
    found = {}
    for path, source in sorted(frozen_inputs(snapshot).items()):
        if source["source"] != "PubChem":
            continue
        receipt, records = read_response(path)
        for record in records:
            cid = str(record["CID"])
            if cid not in cids:
                continue
            identity = {field: record.get(field, "") for field in SOURCE_FIELDS}
            entry = found.setdefault(cid, {"origin": "frozen_phase2", "identity": identity, "responses": []})
            if entry["identity"] != identity:
                raise ValueError("Conflicting identities in the frozen Phase 2 cache")
            entry["responses"].append({
                "request_id": source["request_id"], "url": receipt["url"],
                "retrieved_at": receipt["retrieved_at_utc"],
                "body_sha256": receipt["sha256"], "container_sha256": receipt["cache_sha256"],
            })
    return found


def download(url, settings):
    request = Request(url, headers={"User-Agent": "assay-identity-overlap-audit/1.0",
                                    "Accept": "application/json"})
    opener = build_opener(RejectRedirects())
    for attempt in range(settings["attempts"]):
        time.sleep(settings["delay_seconds"])
        headers = {}
        try:
            try:
                response = opener.open(request, timeout=settings["timeout_seconds"])
            except HTTPError as error:
                response = error
            with response:
                headers = response.headers
                status = response.status
                if status in TRANSIENT:
                    raise TransientResponse(f"HTTP {status}")
                if status != 200 or response.geturl() != url:
                    raise ValueError(f"Unexpected PubChem compound property response: HTTP {status}")
                body = response.read(settings["max_response_bytes"] + 1)
                if len(body) > settings["max_response_bytes"]:
                    raise ValueError("Compound property response exceeded the byte limit")
                meta = {
                    "url": url, "status": status, "retrieved_at": utc_now(),
                    "content_type": headers.get("Content-Type", ""),
                    "etag": headers.get("ETag", ""), "last_modified": headers.get("Last-Modified", ""),
                    "bytes": len(body), "sha256": sha256(body).hexdigest(),
                }
                parse_identity_response(status, meta["content_type"], body)
                if "red" in headers.get("X-Throttling-Control", "").lower():
                    time.sleep(1)
                return body, meta
        except (TransientResponse, URLError, TimeoutError, IncompleteRead) as error:
            wait = max(2 ** attempt, retry_after(headers.get("Retry-After", "")) or 0)
            if attempt + 1 == settings["attempts"] or wait > settings["max_retry_seconds"]:
                raise RuntimeError("Compound property request exhausted its retry budget") from error
            time.sleep(wait)
    raise RuntimeError("Invalid number of compound request attempts")


def validate_batch(records, cids):
    by_cid = {str(record["CID"]): record for record in records}
    if len(by_cid) != len(records) or by_cid.keys() != set(cids):
        raise ValueError("Compound property response CID coverage differs from the request")
    return by_cid


def fetch_batch(root, settings, cids, online):
    if settings["base"] != "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound":
        raise ValueError("Expected the PubChem compound identity endpoint")
    url = f"{settings['base']}/cid/{','.join(cids)}/property/{','.join(PROPERTIES)}/JSON"
    token = sha256(url.encode()).hexdigest()
    # Store metadata and body together so an interrupted write cannot orphan a response.
    path = root / "raw" / f"{token}.json"
    if not path.exists():
        if not online:
            raise FileNotFoundError("Identity response missing from offline replay")
        body, meta = download(url, settings)
        validate_batch(parse_identity_response(200, meta["content_type"], body), cids)
        freeze(path, json_bytes({"metadata": meta, "body_utf8": body.decode("utf-8")}))
    content = path.read_bytes()
    envelope = json.loads(content)
    body, meta = envelope["body_utf8"].encode("utf-8"), envelope["metadata"]
    if (meta["url"] != url or meta["status"] != 200 or not meta["retrieved_at"]
            or meta["bytes"] != len(body) or meta["sha256"] != sha256(body).hexdigest()):
        raise ValueError("Identity response metadata does not match the cached bytes or request")
    records = validate_batch(parse_identity_response(200, meta["content_type"], body), cids)
    receipt = {**meta, "request_id": token, "container_sha256": sha256(content).hexdigest()}
    return {
        cid: {"origin": "pampa_overlap", "identity": {field: row.get(field, "") for field in SOURCE_FIELDS},
              "responses": [receipt]}
        for cid, row in records.items()
    }


def run(sm):
    settings = sm.params.settings
    root = Path(sm.params.snapshot).resolve()
    if (root.name != settings["snapshot"] or settings["snapshot"] == settings["assay_snapshot"]
            or Path(sm.output.receipt).resolve() != root / "identity_receipt.json"):
        raise ValueError("Unexpected overlap snapshot directory")
    raw = Path(sm.input.assay).resolve()
    if raw != root.parent / settings["assay_snapshot"] / "raw" / "assay.csv":
        raise ValueError("Unexpected frozen assay path")
    rows = assay_rows(raw, settings)
    cids = {row[2] for row in rows}
    phase2 = root.parent / settings["binary_snapshot"]
    if Path(sm.input.phase2_manifest).resolve() != phase2 / "frozen_source_manifest.tsv":
        raise ValueError("Expected the frozen Phase 2 source manifest")
    identities = select_cached(phase2, settings["hashes"]["phase2_manifest"], cids)
    missing = sorted(cids - identities.keys(), key=int)
    if (len(identities), len(missing)) != (settings["expected_cached_cids"], settings["expected_new_cids"]):
        raise ValueError("Frozen cache and new identity counts differ from the approved acquisition")
    request = settings["request"]
    size = request["batch_size"]
    if not (1 <= size <= 50 and 1 <= request["attempts"] <= 3 and request["delay_seconds"] >= 0.25):
        raise ValueError("Invalid compound property request limits")
    manifest_path = root / "identity_manifest.json"
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".acquisition.lock").open("ab") as lock:
        flock(lock, LOCK_EX)
        online = (not manifest_path.exists()
                  and os.environ.get("PHASE6_ACQUIRE_OVERLAP") == settings["snapshot"])
        for start in range(0, len(missing), size):
            identities.update(fetch_batch(root, request, missing[start:start + size], online))
        if identities.keys() != cids:
            raise ValueError("Incomplete identity acquisition")
        manifest = {
            "schema": 1, "snapshot": settings["snapshot"], "assay_sha256": settings["hashes"]["assay"],
            "phase2_manifest_sha256": settings["hashes"]["phase2_manifest"],
            "request": dict(request), "identities": identities,
        }
        content = json_bytes(manifest)
        freeze(manifest_path, content)
        write_json(sm.output.receipt, {
            "snapshot": settings["snapshot"], "manifest_sha256": sha256(content).hexdigest(),
            "cached_cids": len(cids) - len(missing), "new_cids": len(missing),
        })
    logging.info("Verified %d frozen Phase 2 identities and %d overlap-snapshot identities",
                 len(cids) - len(missing), len(missing))


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
