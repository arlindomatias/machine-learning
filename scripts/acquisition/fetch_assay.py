"""Freeze a hash-pinned PubChem BioAssay deposit for local audit."""

import hashlib
import logging
import os
from pathlib import Path
from urllib.request import Request, urlopen

from phase2_io import freeze, json_bytes, read_json, rule_log, utc_now, write_json


def run(sm):
    cfg = sm.params.settings
    root = Path(sm.params.snapshot)
    manifest = root / "manifest.json"
    receipts = {}
    for name, (endpoint, expected) in cfg["files"].items():
        path = root / "raw" / name
        url = cfg["base"] + endpoint
        receipt = root / "http" / (name + ".json")
        if receipt.exists():
            data = path.read_bytes()
            meta = read_json(receipt)
        else:
            if manifest.exists() or os.getenv("PHASE6_ACQUIRE_SNAPSHOT") != cfg["snapshot"]:
                raise FileNotFoundError("Restore the assay snapshot or explicitly enable first acquisition")
            with urlopen(Request(url, headers={"User-Agent": "assay-audit/1.0"}), timeout=45) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError("Unexpected PubChem response")
                data = response.read()
                meta = dict(url=url, retrieved_at=utc_now(), status=response.status,
                            content_type=response.headers.get_content_type(),
                            bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if (hashlib.sha256(data).hexdigest() != expected or meta["sha256"] != expected
                or meta["bytes"] != len(data) or meta["url"] != url or meta["status"] != 200):
            raise ValueError(f"Unexpected assay snapshot: {name}")
        freeze(path, data)
        freeze(receipt, json_bytes(meta))
        receipts[name] = meta
    summary = read_json(root / "raw/summary.json")["AssaySummaries"]["AssaySummary"][0]
    for key, field in (("AID", "aid"), ("Version", "version"), ("Revision", "revision"),
                       ("SIDCountAll", "expected_sids"), ("CIDCountAll", "expected_cids")):
        if summary[key] != cfg[field]:
            raise ValueError(f"Assay metadata mismatch: {key}")
    freeze(manifest, json_bytes(receipts))
    write_json(sm.output.receipt, receipts)
    Path(sm.output.assay).symlink_to((root / "raw/assay.csv").resolve())
    logging.info("Verified AID %s and all %d files", cfg["aid"], len(receipts))


with rule_log(snakemake.log[0]):
    run(snakemake)
