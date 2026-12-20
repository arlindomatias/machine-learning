"""Count exact-match citation and matrix labels, without interpreting outcomes."""

import csv
import hashlib
import logging
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def records(path):
    with open(path, encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="\t", strict=True)


def verify_counts(path, observed):
    reported = {}
    for row in records(path):
        status = row["status"]
        if not status or status in reported:
            raise ValueError("Missing or duplicate linkage QC status")
        reported[status] = int(row["count"])
    if reported != dict(observed):
        raise ValueError("Linkage QC counts differ from development links")


def main(sm):
    cfg = sm.params.settings
    tags = {f"sha256.{key}": digest(path) for key, path in sm.input.items()}
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(cfg["support_run"])
    if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
            or source.info.experiment_id != experiment.experiment_id
            or source.data.tags["sha256.audit"] != cfg["audit"]
            or tags["sha256.audit"] != cfg["audit"]):
        raise ValueError("Invalid reference support lineage")
    expected = {r["structure_id"] for r in records(sm.input.audit)
                if r["status"] == "equal" and r["numerical_refs"] == r["categorical_refs"] == cfg["token"]}
    if len(expected) != cfg["expected"]:
        raise ValueError("Unexpected source scope")
    counts, statuses, seen = Counter(), Counter(), set()
    for row in records(sm.input.links):
        expected.remove(row["structure_id"])
        statuses[row["status"]] += 1
        if row["status"] != "exact":
            if any(row[k] for k in ("supplement_id", "reference", "name", "tissue")):
                raise ValueError("Unresolved link discloses source fields")
            continue
        sid = row["supplement_id"]
        if not sid or sid in seen:
            raise ValueError("Non-unique supplement identifier")
        seen.add(sid)
        reference = row["reference"].strip() or "unknown"
        matrix = row["tissue"].strip().casefold() or "unknown"
        counts[reference, matrix] += 1
    verify_counts(sm.input.qc, statuses)
    if expected or not seen:
        raise ValueError("Incomplete development trace or no exact links")
    with open(sm.output.table, "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["supplement_reference", "matrix_label", "exact_structures"])
        for (ref, matrix), n in sorted(counts.items()):
            writer.writerow([ref, matrix, n])
    tags["source.run"] = source.info.run_id
    tags["sha256.archive"] = cfg["archive"]
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    with mlflow.start_run(experiment_id=experiment.experiment_id, run_name="phase6-supplement-trace",
                          tags=tags) as run:
        mlflow.log_params({key: cfg[key] for key in ("token", "doi", "member_sha256", "expected")})
        mlflow.log_metrics(dict(exact=len(seen), unresolved=cfg["expected"] - len(seen)))
        for path in (sm.input.qc, sm.output.table):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                    artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError("Aggregate artifact mismatch")
    Path(sm.output.run).write_text(run.info.run_id + "\n")
    logging.info("Verified supplement trace %s", run.info.run_id)


logging.basicConfig(filename=snakemake.log[0], level=logging.INFO)
main(snakemake)
