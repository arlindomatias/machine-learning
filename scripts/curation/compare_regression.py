"""Compare aggregate logBB fields only after exact development identity linkage."""

import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, write_tsv


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def records(path):
    with open(path, newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream, delimiter="\t", strict=True)


def record_key(row):
    return row["source"], row["source_version"], row["source_record_id"]


def number(text, missing):
    if text.strip() in missing:
        return None
    try:
        value = Decimal(text.strip())
        if value.is_finite():
            return value
    except InvalidOperation:
        pass
    raise ValueError("Unexpected logBB field: review qualifiers before comparison")


def verify_artifact(run_id, path):
    with TemporaryDirectory() as tmp:
        copy = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=Path(path).name,
                                                   dst_path=tmp)
        if digest(copy) != digest(path):
            raise ValueError(f"Artifact mismatch: {path}")


def compare(sm, receipt):
    missing = set(sm.params.missing)

    def tokens(text):
        return {v.strip() for v in text.split(sm.params.separator)} - missing

    dev = {r["structure_id"]: r["scaffold_fold"] for r in records(sm.input.development)}
    members = {record_key(r): r["structure_id"] for r in records(sm.input.membership)
               if r["structure_id"] in dev and r["strict_primary"] == "1"}
    categorical = {members[record_key(r)]: r for r in records(sm.input.evidence) if record_key(r) in members}
    inventory = next(r for r in records(sm.input.inventory) if r["scope"] == "all")
    if set(categorical) != set(dev) or len(dev) != int(inventory["n_structures"]):
        raise ValueError("Strict membership differs from the reviewed evidence inventory")
    linked, flags = {}, defaultdict(set)
    for row in records(sm.input.links):
        rid, sid = row["regression_id"], row["structure_id"]
        if rid in linked or (row["status"] == "exact" and sid not in dev):
            raise ValueError("Invalid numerical source link")
        linked[rid] = sid if row["status"] == "exact" else None
        if row["status"] != "exact":
            for candidate in filter(None, row["candidate_ids"].split(";")):
                if candidate not in dev:
                    raise ValueError("Non-development candidate in link audit")
                flags[candidate].add(row["status"])
    numerical = defaultdict(list)
    for row in records(sm.input.regression):
        sid = linked.pop(row["NO."])
        if sid is not None:
            numerical[sid].append(row)
    if linked or receipt["rows"] != sum(1 for _ in records(sm.input.links)):
        raise ValueError("Incomplete numerical file reconciliation")

    details, rows = [], []
    references = defaultdict(Counter)
    for sid, cat in categorical.items():
        original = number(cat["aggregate_logbb_as_reported"], missing)
        old_refs = tokens(cat["reference_as_reported"])
        matches = numerical[sid]
        values = [number(r["logBB"], missing) for r in matches]
        if not matches:
            status = "no_exact_link"
        elif len(matches) > 1:
            status = "multiple_exact_records"
        elif values[0] is None:
            status = "missing_numerical_value"
        elif original is None:
            status = "numerical_only"
        elif original == values[0]:
            status = "equal"
        else:
            status = "different"
        unique = len(matches) == 1
        new_refs = tokens(matches[0]["reference"]) if unique else set()
        if original is not None:
            for token in old_refs:
                references[token]["categorical_numeric"] += 1
        if unique:
            for token in new_refs:
                references[token]["numerical_unique"] += 1
            for token in old_refs & new_refs:
                references[token]["shared_on_structure"] += 1
        rows.append(dict(fold=dev[sid], numeric=original is not None, status=status, flags=flags[sid],
                         same_refs=unique and old_refs == new_refs, unique=unique,
                         group=matches[0]["group"] if unique else "",
                         multiple_values=len(set(values) - {None}) > 1,
                         delta=abs(values[0] - original) if status in ("equal", "different") else None))
        for match, value in zip(matches, values):
            details.append(dict(structure_id=sid, categorical_id=cat["source_record_id"],
                                regression_id=match["NO."], status=status,
                                categorical_logbb=original, numerical_logbb=value,
                                numerical_group=match["group"], categorical_refs="|".join(sorted(old_refs)),
                                numerical_refs="|".join(sorted(tokens(match["reference"])))))
    if sum(r["numeric"] for r in rows) != int(inventory["numeric_logbb"]):
        raise ValueError("Categorical logBB denominator changed")
    if not details:
        raise ValueError("No exact development matches")
    write_tsv(sm.output.audit, details[0].keys(), details)
    fields = ["categorical_numeric", "numerical_unique", "shared_on_structure"]
    write_tsv(sm.output.references, ["reference_token", *fields],
              (dict(reference_token=t, **{k: c[k] for k in fields}) for t, c in sorted(references.items())))
    summary = []
    for fold in ["all", *sorted(set(dev.values()))]:
        part = [r for r in rows if fold == "all" or r["fold"] == fold]
        counts = Counter(r["status"] for r in part)
        unresolved = [r for r in part if r["numeric"] and r["status"] == "no_exact_link"]
        groups = Counter(r["group"] for r in part if r["unique"])
        if set(groups) - set("ABCD"):
            raise ValueError("Unexpected numerical curation group")
        summary.append(dict(
            fold=fold, structures=len(part), categorical_numeric=sum(r["numeric"] for r in part),
            unique_exact=sum(groups.values()), no_exact_link=counts["no_exact_link"],
            numeric_without_exact_link=len(unresolved),
            unresolved_with_inchi_cid_conflict=sum(
                "discordant_reported_inchi_and_cid" in r["flags"] for r in unresolved),
            unresolved_with_ambiguous_cid=sum("ambiguous_reported_cid" in r["flags"] for r in unresolved),
            unresolved_without_candidate=sum(not r["flags"] for r in unresolved),
            multiple_exact_records=counts["multiple_exact_records"],
            multiple_distinct_values=sum(r["multiple_values"] for r in part),
            equal=counts["equal"], different=counts["different"], numerical_only=counts["numerical_only"],
            missing_numerical_value=counts["missing_numerical_value"],
            max_abs_difference=max((r["delta"] for r in part if r["delta"] is not None), default=None),
            same_reference_set=sum(r["same_refs"] for r in part),
            **{f"numerical_group_{g}": groups[g] for g in "ABCD"}))
    write_tsv(sm.output.table, summary[0].keys(), summary)
    return summary[0]


def main(sm):
    cfg = sm.params.settings
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items()}
    for k, expected in sm.params.hashes.items():
        if tags[f"sha256.{k}"] != expected:
            raise ValueError(f"Changed input: {k}")
    receipt = json.loads(Path(sm.input.receipt).read_text())
    if receipt["sha256"] != cfg["sha256"] or receipt["git_blob_sha1"] != cfg["git_blob_sha1"]:
        raise ValueError("Unexpected source receipt")
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(cfg["inventory_run"])
    if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
            or source.info.experiment_id != experiment.experiment_id):
        raise ValueError("Invalid inventory run")
    verify_artifact(source.info.run_id, sm.input.inventory)
    totals = compare(sm, receipt)
    tags["source.inventory"] = source.info.run_id
    tags["sha256.local_audit"] = digest(sm.output.audit)
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    with mlflow.start_run(run_name="phase6-numerical-overlap", experiment_id=experiment.experiment_id,
                          tags=tags) as run:
        mlflow.log_params(dict(release=receipt["release"], source_rows=receipt["rows"],
                               scope="strict_development", unit="structure"))
        mlflow.log_metrics({k: float(v) for k, v in totals.items() if k != "fold" and v is not None})
        for path in (sm.input.receipt, sm.input.qc, sm.output.table, sm.output.references):
            mlflow.log_artifact(path)
            verify_artifact(run.info.run_id, path)
    Path(sm.output.run).write_text(run.info.run_id + "\n")


with rule_log(snakemake.log[0]):
    main(snakemake)
