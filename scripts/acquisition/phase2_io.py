"""Shared file and schema handling for benchmark acquisition and linkage."""

import csv
import io
import json
import logging
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from fcntl import LOCK_EX, flock
from functools import cache
from hashlib import sha1, sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def rule_log(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=path, filemode="a", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        yield
    except Exception:
        logging.exception("Rule failed")
        raise


@contextmanager
def staged_file(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
        staged = Path(stream.name)
    try:
        yield staged
    finally:
        staged.unlink(missing_ok=True)


def freeze(path, content):
    """Publish an immutable cache entry, or verify the bytes already there."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # The dataset volume is exFAT: it supports rename, but not hard links.
    with (path.parent / ".write.lock").open("ab") as lock:
        flock(lock, LOCK_EX)
        if path.exists():
            if path.read_bytes() != content:
                raise ValueError(f"Immutable cache entry differs: {path}")
        else:
            with staged_file(path) as staged:
                staged.write_bytes(content)
                staged.replace(path)


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def read_json(path):
    return json.loads(Path(path).read_bytes())


@cache
def frozen_inputs(snapshot):
    """Read the persistent input allowlist, independently of workflow outputs."""
    manifest = snapshot / "frozen_source_manifest.tsv"
    try:
        stream = manifest.open(encoding="utf-8", newline="")
    except FileNotFoundError as error:
        if os.environ.get("PHASE2_ACQUIRE_SNAPSHOT") == str(snapshot.resolve()):
            marker = snapshot / ".open-acquisition"
            if not snapshot.exists():
                snapshot.mkdir(parents=True, exist_ok=False)
                freeze(marker, b"Initial acquisition explicitly authorized.\n")
            if marker.is_file():
                return None
        raise FileNotFoundError(f"Frozen source manifest missing: {manifest}; restore it before replay") from error

    data_root = Path(os.environ["DATA"])
    inputs = {}
    with stream:
        reader = csv.DictReader(stream, delimiter="\t")
        required = {"snapshot", "source", "raw_locator", "bytes", "sha256", "container_sha256", "request_id"}
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            raise ValueError(f"Invalid frozen source manifest header: {manifest}")
        for row in reader:
            path = (data_root / row["raw_locator"]).resolve()
            if (row["snapshot"] != snapshot.name or not path.is_relative_to(snapshot.resolve())
                    or path in inputs):
                raise ValueError(f"Invalid or repeated frozen input at {manifest}:{reader.line_num}")
            inputs[path] = row
    if not inputs:
        raise ValueError(f"Frozen source manifest is empty: {manifest}")
    return inputs


def read_snapshot_input(snapshot, path):
    """Return only manifest-listed bytes when replaying a frozen snapshot."""
    inputs = frozen_inputs(snapshot)
    if inputs is None:
        return path.read_bytes(), None
    expected = inputs.get(path.resolve())
    if expected is None:
        raise ValueError(f"Input is not listed in the frozen source manifest: {path}")
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise FileNotFoundError(f"Frozen input missing: {path}; restore the verified bytes") from error
    digest = expected["container_sha256"] or expected["sha256"]
    if sha256(content).hexdigest() != digest:
        raise ValueError(f"Frozen input SHA-256 mismatch: {path}")
    return content, expected


def write_json(path, obj):
    with staged_file(path) as staged:
        staged.write_bytes(json_bytes(obj))
        staged.replace(path)


def write_tsv(path, fieldnames, rows):
    with staged_file(path) as staged:
        with staged.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        staged.replace(path)


def checked_tsv(content, source):
    """Check the expected Git blob before decoding and validating every record."""
    if len(content) != source["bytes"]:
        raise ValueError(f"Unexpected source size: {len(content)}")
    blob = sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
    if blob != source["git_blob_sha1"]:
        raise ValueError(f"Unexpected Git blob: {blob}")

    reader = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""),
                            delimiter="\t", strict=True)
    columns = reader.fieldnames
    mapping = source["source_fields"]
    if (not columns or len(columns) != len(set(columns))
            or set(columns) != set(source["expected_header"])
            or not set(mapping.values()) <= set(columns)):
        raise ValueError(f"Unexpected source header: {columns!r}")

    records = []
    seen = set()
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Incorrect number of fields at TSV line {reader.line_num}")
        record = {field: row[column] for field, column in mapping.items()}
        record_id = record["record_id"]
        if not record_id or record_id in seen:
            raise ValueError(f"Missing or repeated record ID at TSV line {reader.line_num}")
        if record["group"] not in source["group_roles"] or record["label"] not in source["label_values"]:
            raise ValueError(f"Unapproved class or group for record {record_id}")
        seen.add(record_id)
        record["source_line_end"] = reader.line_num
        records.append(record)
    if not records:
        raise ValueError("Validated source contains no records")
    return records, columns


def read_benchmark(receipt, source):
    content, _ = read_snapshot_input(Path(receipt["snapshot"]), Path(receipt["raw_file"]))
    if sha256(content).hexdigest() != receipt["sha256"]:
        raise ValueError("Benchmark content differs from the acquisition receipt")
    records, columns = checked_tsv(content, source)
    if len(records) != receipt["rows"] or columns != receipt["columns"]:
        raise ValueError("Benchmark record count or columns differ from the acquisition receipt")
    return records


def missing(value, source):
    return value.strip() in source["missing_values"]


def query_identity(record, source):
    """Use a reported positive integer CID; otherwise use a full standard InChIKey."""
    from rdkit.Chem import inchi

    if source["group_roles"][record["group"]] == "audit_only":
        return "", "", "audit_only_group"
    cid = record["cid"].strip()
    if not missing(cid, source):
        if not re.fullmatch(r"[1-9][0-9]*", cid):
            return "", "", "invalid_reported_cid"
        return "cid", cid, ""
    reported_inchi = record["inchi"].strip()
    if not reported_inchi.startswith("InChI=1S/"):
        return "", "", "no_queryable_structure_identifier"
    key = inchi.InchiToInchiKey(reported_inchi)
    if not key:
        return "", "", "no_queryable_structure_identifier"
    return "inchikey", key, ""
