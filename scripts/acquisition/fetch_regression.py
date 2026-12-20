"""Verify and freeze a separately authorized numerical benchmark snapshot."""

import csv
import io
import logging
import os
from hashlib import sha1, sha256
from pathlib import Path
from urllib.request import Request, urlopen

from phase2_io import freeze, json_bytes, read_json, rule_log, utc_now, write_json


def run(sm):
    cfg, source = sm.params.settings, sm.params.source
    root = Path(sm.params.snapshot)
    raw = root / "raw" / source["release"] / cfg["path"]
    manifest = root / "manifest.json"
    url = source["url"].removesuffix(source["path"]) + cfg["path"]
    if raw.exists() or manifest.exists():
        content = raw.read_bytes()
        prior = read_json(manifest)
        metadata = {k: prior[k] for k in ("retrieved_at_utc", "content_type", "http_status", "etag")}
    else:
        if os.getenv("PHASE6_ACQUIRE_SNAPSHOT") != cfg["snapshot"]:
            raise FileNotFoundError("Restore the numerical snapshot; first acquisition requires explicit opt-in")
        request = Request(url, headers={"User-Agent": "benchmark-acquisition/1.0"})
        with urlopen(request, timeout=60) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError("Unexpected numerical source response")
            content = response.read(cfg["bytes"] + 1)
            metadata = dict(retrieved_at_utc=utc_now(), content_type=response.headers.get_content_type(),
                            http_status=response.status, etag=response.headers.get("ETag", ""))
    blob = sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
    if (len(content) != cfg["bytes"] or blob != cfg["git_blob_sha1"]
            or sha256(content).hexdigest() != cfg["sha256"]):
        raise ValueError("Numerical source size or Git blob mismatch")
    reader = csv.reader(io.StringIO(content.decode("utf-8"), newline=""), delimiter="\t", strict=True)
    header = next(reader)
    if header != list(cfg["expected_header"]):
        raise ValueError("Numerical source schema changed")
    seen = set()
    for row in reader:
        if len(row) != len(header) or not row[0].strip() or row[0] in seen:
            raise ValueError(f"Invalid row width or source ID at line {reader.line_num}")
        seen.add(row[0])
    if not seen:
        raise ValueError("No numerical source rows")
    receipt = dict(**metadata, source=source["name"], release=source["release"], url=url,
                   license=source["license"], citation=source["citation"], git_blob_sha1=blob,
                   sha256=sha256(content).hexdigest(), bytes=len(content), rows=len(seen), columns=header)
    freeze(raw, content)
    freeze(manifest, json_bytes(receipt))
    write_json(sm.output.receipt, receipt)
    Path(sm.output.regression).symlink_to(raw.resolve())
    logging.info("Verified %d rows, SHA-256 %s", len(seen), receipt["sha256"])


with rule_log(snakemake.log[0]):
    run(snakemake)
