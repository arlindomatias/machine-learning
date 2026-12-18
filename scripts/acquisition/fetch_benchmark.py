"""Acquire one pinned TSV and verify its Git blob and classification schema."""

import logging
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

from phase2_io import (
    checked_tsv, freeze, frozen_inputs, json_bytes, read_json, read_snapshot_input,
    rule_log, utc_now, write_json,
)


HTTP_FIELDS = ("url", "effective_url", "retrieved_at_utc", "http_status", "content_type", "etag", "last_modified")


def run(source, snapshot, receipt_path):
    raw_dir = snapshot / "raw" / source["name"] / source["release"]
    raw_path = raw_dir / Path(source["path"]).name
    upstream_path = raw_dir / "http.json"
    frozen = frozen_inputs(snapshot) is not None
    if frozen or (raw_path.is_file() and upstream_path.is_file()):
        content, expected = read_snapshot_input(snapshot, raw_path)
        upstream = read_json(upstream_path)
        if upstream["url"] != source["url"]:
            raise ValueError("Cached source URL differs from the configured source")
        if frozen and (expected["source_version"] != source["release"]
                       or any(str(upstream[field]) != expected[field] for field in HTTP_FIELDS)):
            raise ValueError(f"Source metadata differs from the frozen manifest: {upstream_path}")
    else:
        request = Request(source["url"], headers={"User-Agent": "benchmark-acquisition/1.0"})
        with urlopen(request, timeout=60) as response:
            content = response.read(source["bytes"] + 1)
            upstream = {
                "url": request.full_url,
                "effective_url": response.geturl(),
                "retrieved_at_utc": utc_now(),
                "http_status": response.status,
                "content_type": response.headers.get("Content-Type", ""),
                "etag": response.headers.get("ETag", ""),
                "last_modified": response.headers.get("Last-Modified", ""),
            }

    records, columns = checked_tsv(content, source)
    if not frozen:
        freeze(raw_path, content)
        freeze(upstream_path, json_bytes(upstream))
    receipt = {
        **upstream,
        "raw_file": str(raw_path),
        "source_path": source["path"],
        "snapshot": str(snapshot),
        "release": source["release"],
        "source": source["name"],
        "schema_version": source["schema_version"],
        "git_blob_sha1": source["git_blob_sha1"],
        "sha256": sha256(content).hexdigest(),
        "bytes": len(content),
        "columns": columns,
        "rows": len(records),
    }
    write_json(receipt_path, receipt)
    logging.info("Verified %d records, Git blob %s, SHA-256 %s",
                 len(records), receipt["git_blob_sha1"], receipt["sha256"])


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake.config["source"], Path(snakemake.params.snapshot), snakemake.output.receipt)
