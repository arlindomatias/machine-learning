"""Resolve PubChem compound identities by bounded, cached PUG-REST requests."""

import base64
import http.client
import json
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from phase2_io import (
    freeze, frozen_inputs, json_bytes, query_identity, read_benchmark, read_json,
    read_snapshot_input, rule_log, utc_now, write_json,
)


PROPERTIES = ("InChI", "InChIKey", "SMILES")
TRANSIENT = {408, 429, 500, 502, 503, 504}


class TransientResponse(Exception):
    """No usable response was received, so the lookup remains unresolved."""


def parse_identity_response(status, content_type, body):
    if content_type.partition(";")[0].strip().lower() != "application/json":
        raise TransientResponse(f"Expected JSON; received {content_type!r} (HTTP {status})")
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as error:
        raise TransientResponse(f"Invalid JSON (HTTP {status})") from error
    if not isinstance(payload, dict):
        raise TransientResponse("Expected an object in the PubChem response")
    fault = payload.get("Fault")
    if status == 404 and isinstance(fault, dict) and fault.get("Code") == "PUGREST.NotFound":
        return []
    if status != 200:
        raise ValueError(f"Unexpected PubChem HTTP {status}: {payload.get('Fault')!r}")
    table = payload.get("PropertyTable")
    records = table.get("Properties") if isinstance(table, dict) else None
    if not isinstance(records, list) or not records:
        raise TransientResponse("Successful response has no PubChem property records")

    seen = set()
    for record in records:
        if not isinstance(record, dict) or set(record) - {"CID", *PROPERTIES}:
            raise ValueError("PubChem identity response contains unexpected fields")
        cid = record.get("CID")
        if type(cid) is not int or cid < 1 or cid in seen:
            raise ValueError("PubChem property records have invalid or duplicate CIDs")
        if any(not isinstance(record.get(field, ""), str) for field in PROPERTIES):
            raise ValueError("PubChem identity properties must be strings when returned")
        seen.add(cid)
    return records


def read_response(path):
    path = Path(path)
    envelope_bytes, expected = read_snapshot_input(path.parents[2], path)
    envelope = json.loads(envelope_bytes)
    body = base64.b64decode(envelope["body_base64"], validate=True)
    if len(body) != envelope["bytes"] or sha256(body).hexdigest() != envelope["sha256"]:
        raise ValueError(f"PubChem cached body failed integrity check: {path}")
    token = sha256(envelope["url"].encode()).hexdigest()
    if path.stem != token:
        raise ValueError(f"PubChem cache entry does not match its request: {path}")
    if expected is not None and (
        expected["request_id"] != token or expected["sha256"] != envelope["sha256"]
        or int(expected["bytes"]) != len(body)
    ):
        raise ValueError(f"PubChem payload metadata differs from the frozen manifest: {path}")
    records = parse_identity_response(envelope["http_status"], envelope["content_type"], body)
    envelope.pop("body_base64")
    envelope["cache_sha256"] = sha256(envelope_bytes).hexdigest()
    return envelope, records


def retry_after(value):
    if not value:
        return 0
    if value.isdigit():
        return int(value)
    try:
        return max(0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 0


class PubChemCache:
    def __init__(self, settings, raw_dir):
        self.settings = settings
        self.raw_dir = raw_dir
        self.frozen = frozen_inputs(raw_dir.parents[1])
        self.entries = {}
        self.requests = 0
        self.next_request = 0
        rate = settings["requests_per_second"]
        batches = (settings["cid_batch_size"], settings["inchikey_batch_size"])
        if not 0 < rate <= 5 or not all(1 <= size <= 100 for size in batches):
            raise ValueError("PubChem rate must be in (0, 5] and batch size in [1, 100]")
        self.interval = 1 / rate

    def request(self, namespace, values):
        url = f"{self.settings['url']}/{namespace}/{','.join(values)}/property/{','.join(PROPERTIES)}/JSON"
        token = sha256(url.encode()).hexdigest()
        path = self.raw_dir / f"{token}.json"
        if self.frozen is not None or path.is_file():
            envelope, records = read_response(path)
        else:
            envelope, records = self._download(url, path)
        self.entries[token] = envelope["cache_sha256"]
        return token, records

    def _download(self, url, path):
        settings = self.settings
        request = Request(url, headers={
            "User-Agent": "benchmark-identity-acquisition/1.0",
            "Accept": "application/json",
        })
        for attempt in range(settings["attempts"]):
            if self.requests >= settings["max_requests"]:
                raise RuntimeError("PubChem request budget exhausted; completed entries remain cached")
            time.sleep(max(0, self.next_request - time.monotonic()))
            self.requests += 1
            self.next_request = time.monotonic() + self.interval
            headers = {}
            try:
                try:
                    response = urlopen(request, timeout=settings["timeout_seconds"])
                except HTTPError as error:
                    response = error
                with response:
                    headers = response.headers
                    content_type = headers.get("Content-Type", "")
                    status = response.status
                    if status in TRANSIENT:
                        raise TransientResponse(f"HTTP {status}")
                    if status not in (200, 404):
                        raise RuntimeError(f"Unexpected PubChem HTTP {status} for {url}")
                    body = response.read(settings["max_response_bytes"] + 1)
                    if len(body) > settings["max_response_bytes"]:
                        raise RuntimeError("PubChem response exceeded configured byte limit")
                    records = parse_identity_response(status, content_type, body)
                    throttle = headers.get("X-Throttling-Control", "")
                    if "red" in throttle.lower():
                        self.next_request = max(self.next_request, time.monotonic() + 4 * self.interval)
                    envelope = {
                        "url": url,
                        "effective_url": response.geturl(),
                        "retrieved_at_utc": utc_now(),
                        "http_status": status,
                        "content_type": content_type,
                        "etag": headers.get("ETag", ""),
                        "last_modified": headers.get("Last-Modified", ""),
                        "throttling": throttle,
                        "bytes": len(body),
                        "sha256": sha256(body).hexdigest(),
                        "body_base64": base64.b64encode(body).decode("ascii"),
                    }
                content = json_bytes(envelope)
                freeze(path, content)
                envelope["cache_sha256"] = sha256(content).hexdigest()
                return envelope, records
            except (TransientResponse, URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as error:
                logging.warning("Request %s attempt %d: %s", path.stem, attempt + 1, error)
                wait = max(2 ** attempt, retry_after(headers.get("Retry-After", "")))
                if attempt + 1 == settings["attempts"] or wait > settings["max_retry_wait_seconds"]:
                    raise RuntimeError(f"PubChem request unresolved: {url}") from error
                self.next_request = max(self.next_request, time.monotonic() + wait)
        raise RuntimeError(f"No PubChem attempts configured: {url}")


def lookup(cache, namespace, values):
    response_id, records = cache.request(namespace, values)
    key = "CID" if namespace == "cid" else "InChIKey"
    by_query = {}
    for record in records:
        by_query.setdefault(str(record.get(key, "")), []).append(record["CID"])

    for query in values:
        candidates = by_query.get(query, [])
        if candidates:
            yield query, {"status": "found", "response_id": response_id, "candidate_cids": candidates}
        elif len(values) == 1:
            # A returned replacement is discordant; only a typed singleton 404 is a no-match.
            yield query, {
                "status": "discordant_lookup" if records else "not_found",
                "response_id": response_id,
                "candidate_cids": [record["CID"] for record in records],
            }
        else:
            # PUG-REST may fail a whole batch if it cannot resolve one key.
            yield from lookup(cache, namespace, [query])


def run(source, settings, snapshot, receipt_path, index_path):
    receipt = read_json(receipt_path)
    if receipt["snapshot"] != str(snapshot):
        raise ValueError("Source receipt was created for another snapshot")
    records = read_benchmark(receipt, source)
    queries = {"cid": set(), "inchikey": set()}
    for record in records:
        namespace, value, reason = query_identity(record, source)
        if not reason:
            queries[namespace].add(value)

    cache = PubChemCache(settings, snapshot / "raw" / settings["name"])
    entries = {}
    for namespace, identifiers in queries.items():
        values = sorted(identifiers, key=int if namespace == "cid" else None)
        size = settings[f"{namespace}_batch_size"]
        logging.info("Resolving %d distinct %s lookups in batches of at most %d",
                     len(values), namespace, size)
        results = {}
        for start in range(0, len(values), size):
            results.update(lookup(cache, namespace, values[start:start + size]))
        if results.keys() != identifiers:
            raise RuntimeError(f"Unresolved {namespace} lookups: {identifiers - results.keys()}")
        entries[namespace] = results
    if cache.frozen is not None:
        expected_responses = {
            row["request_id"]: row["container_sha256"] for row in cache.frozen.values()
            if row["source"] == settings["name"]
        }
        if cache.entries != expected_responses:
            raise ValueError("The PubChem replay did not use exactly the frozen response inventory")
    write_json(index_path, {
        "benchmark_sha256": receipt["sha256"],
        "snapshot": str(snapshot),
        "pubchem": settings["name"],
        "entries": entries,
        "responses": cache.entries,
    })
    logging.info("Indexed %d response bodies (%d HTTP requests made in this execution)",
                 len(cache.entries), cache.requests)


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake.config["source"], snakemake.config["pubchem"], Path(snakemake.params.snapshot),
            snakemake.input.receipt, snakemake.output.index)
