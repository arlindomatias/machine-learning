"""Describe citation overlap within an independently reviewed exact-link audit."""

import csv
import hashlib
import logging
import subprocess
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows(path):
    with open(path, newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream, delimiter="\t", strict=True)


def main(sm):
    cfg = sm.params.settings
    tags = {f"sha256.{key}": digest(path) for key, path in sm.input.items()}
    for key in ("audit", "references"):
        if tags[f"sha256.{key}"] != cfg[key]:
            raise ValueError(f"Changed numerical audit input: {key}")
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(cfg["source_run"])
    if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
            or source.info.experiment_id != experiment.experiment_id
            or source.data.tags["sha256.local_audit"] != cfg["audit"]):
        raise ValueError("Invalid numerical audit lineage")

    support = defaultdict(set)
    structures, single = set(), set()
    for row in rows(sm.input.audit):
        sid = row["structure_id"]
        tokens = set(row["numerical_refs"].split("|"))
        if (not sid or sid in structures or row["status"] != "equal" or "" in tokens
                or tokens != set(row["categorical_refs"].split("|"))):
            raise ValueError("Expected one concordant reference set per exact match")
        structures.add(sid)
        if len(tokens) == 1:
            single.add(sid)
        for token in tokens:
            support[token].add(sid)
    expected = {r["reference_token"]: int(r["numerical_unique"]) for r in rows(sm.input.references)}
    if expected != {t: len(ids) for t, ids in support.items()}:
        raise ValueError("Reference counts differ from the reviewed table")

    with open(sm.output.table, "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["reference_token", "structures", "sole_reference", "shared_structures",
                         "overlapping_tokens", "identical_support_tokens"])
        for token, ids in sorted(support.items()):
            others = {t for t, group in support.items() if t != token and ids & group}
            identical = sorted(t for t in others if support[t] == ids)
            writer.writerow([token, len(ids), len(ids & single), len(ids - single),
                             len(others), "|".join(identical)])

    tags["source.run"] = source.info.run_id
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    with mlflow.start_run(experiment_id=experiment.experiment_id, run_name="phase6-reference-support",
                          tags=tags) as run:
        mlflow.log_metrics(dict(structures=len(structures), single_reference=len(single),
                                multiple_references=len(structures - single), tokens=len(support)))
        mlflow.log_artifact(sm.output.table)
        with TemporaryDirectory() as tmp:
            copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                artifact_path=Path(sm.output.table).name, dst_path=tmp)
            if digest(copy) != digest(sm.output.table):
                raise ValueError("Reference support artifact mismatch")
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")
    logging.info("Verified reference support run %s", run.info.run_id)


logging.basicConfig(filename=snakemake.log[0], level=logging.INFO)
main(snakemake)
