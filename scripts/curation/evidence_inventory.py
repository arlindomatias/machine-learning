"""Inventory aggregate evidence fields on the frozen development membership."""

import csv
import hashlib
import logging
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "modeling"))
from paired_brier import scaffold_components


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def records(path):
    with open(path, newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream, delimiter="\t", strict=True)


def key(row):
    return row["source"], row["source_version"], row["source_record_id"]


def assemble(sm, dev):
    cfg = sm.params.settings
    membership = {}
    for row in records(sm.input.membership):
        if row["structure_id"] not in dev.index:
            continue
        if row["strict_primary"] != "1" or key(row) in membership:
            raise ValueError("Unexpected development membership")
        membership[key(row)] = row
    if (len(membership) != len(dev)
            or {r["structure_id"] for r in membership.values()} != set(dev.index)):
        raise ValueError("Expected one strict source record per development structure")
    references = defaultdict(set)
    for row in records(sm.input.references):
        if key(row) in membership:
            references[key(row)].add(row["reference_token"])

    rows = {}
    for row in records(sm.input.evidence):
        record = key(row)
        if record not in membership:
            continue
        link = membership[record]
        sid = link["structure_id"]
        if sid in rows or any(row[k] != link[k] for k in ("source_group", "compound_id", "source_line_end")):
            raise ValueError("Evidence linkage mismatch")
        for field in ("endpoint", "evidence_type", "measurement_status", "assay_metadata_status"):
            if row[field] != cfg[field]:
                raise ValueError(f"Unexpected evidence scope: {field}")
        tokens = {s.strip() for s in row["reference_as_reported"].split(sm.params.separator)}
        tokens -= set(sm.params.missing)
        if tokens != references[record]:
            raise ValueError("Reference token mismatch")
        raw = row["aggregate_logbb_as_reported"].strip()
        if raw in sm.params.missing:
            value = np.nan
        else:
            # Do not silently coerce inequalities, ranges or invalid observations.
            value = float(raw)
            if not np.isfinite(value):
                raise ValueError("Invalid aggregate logBB")
        rows[sid] = dict(group=link["source_group"], logbb=value, tokens=tokens,
                         assay_status=row["assay_metadata_status"])
    if set(rows) != set(dev.index):
        raise ValueError("Incomplete evidence coverage")
    return dev.join(pd.DataFrame.from_dict(rows, orient="index"), validate="one_to_one")


def summarize(data, scope):
    numeric = data[data.logbb.notna()]
    values = numeric.logbb
    scaffolds = numeric.scaffold_id
    counts = numeric.component.value_counts()
    return dict(
        scope=scope, n_structures=len(data), numeric_logbb=len(numeric),
        missing_logbb=len(data) - len(numeric), numeric_fraction=len(numeric) / len(data),
        numeric_group_A=int((numeric.group == "A").sum()),
        numeric_group_B=int((numeric.group == "B").sum()),
        minimum=values.min(), q25=values.quantile(.25), median=values.median(),
        q75=values.quantile(.75), maximum=values.max(),
        numeric_components=len(counts), largest_numeric_component=counts.max(),
        numeric_nonempty_scaffolds=scaffolds[scaffolds != ""].nunique(),
        numeric_without_scaffold=int((scaffolds == "").sum()),
        numeric_reference_tokens=len(set().union(*numeric.tokens)),
        numeric_without_reference=sum(not t for t in numeric.tokens),
        numeric_multiple_references=sum(len(t) > 1 for t in numeric.tokens),
        rows_without_individual_assay_metadata=int(
            (data.assay_status == "not_reported_for_individual_observations").sum()),
    )


def main(sm):
    cfg, frozen = sm.params.settings, sm.params.frozen
    matrices = dict(zip(sm.params.matrix_names, sm.input.matrices, strict=True))
    paths = {k: v for k, v in sm.input.items() if k != "matrices"}
    tags = {f"sha256.{k}": digest(v) for k, v in {**paths, **matrices}.items()}
    checks = {"development": frozen["development"], "index": frozen["index"],
              "membership": sm.params.membership_hash, "references": cfg["references"],
              "evidence": cfg["evidence"], **frozen["matrices"]}
    for name, expected in checks.items():
        if tags[f"sha256.{name}"] != expected:
            raise ValueError(f"Changed frozen input: {name}")
    dev = pd.read_csv(sm.input.development, sep="\t", usecols=["row_index", "structure_id", "scaffold_fold"])
    dev = dev.set_index("structure_id", verify_integrity=True).sort_values("row_index")
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False,
                        usecols=["structure_id", "row_index", "related_form_group_id", "scaffold_id"])
    dev["component"] = scaffold_components(dev, index, (np.load(p, mmap_mode="r") for p in matrices.values()))
    if dev.groupby("component").scaffold_fold.nunique().max() != 1:
        raise ValueError("Development component crosses folds")
    dev["scaffold_id"] = index.set_index("structure_id").loc[dev.index, "scaffold_id"]
    data = assemble(sm, dev)
    summary = [summarize(data, "all")]
    summary.extend(summarize(part, f"fold_{fold}") for fold, part in data.groupby("scaffold_fold"))
    pd.DataFrame(summary).to_csv(sm.output.table, index=False, sep="\t")
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    mlflow.set_experiment(sm.params.experiment)
    for name, fields in [("dataset_run", ["evidence"]), ("feature_run", ["membership", "references"])]:
        source = mlflow.get_run(cfg[name])
        hashes = {t.value for item in source.inputs.dataset_inputs for t in item.tags if t.key == "dataset.sha256"}
        if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
                or not all(checks[k] in hashes for k in fields)):
            raise ValueError(f"Invalid source: {name}")
        tags[f"source.{name}"] = source.info.run_id
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    with mlflow.start_run(run_name="phase6-development-evidence-inventory", tags=tags) as run:
        mlflow.log_params(dict(scope="strict_development", unit="structure", evidence_type=cfg["evidence_type"]))
        mlflow.log_metrics({k: v for k, v in summary[0].items() if k != "scope" and pd.notna(v)})
        mlflow.log_artifact(sm.output.table)
        with TemporaryDirectory() as tmp:
            copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                      artifact_path=Path(sm.output.table).name, dst_path=tmp)
            if digest(copy) != digest(sm.output.table):
                raise ValueError("MLflow evidence inventory mismatch")
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")
    logging.info("Verified aggregate evidence inventory %s", run.info.run_id)


logging.basicConfig(filename=snakemake.log[0], filemode="w", level=logging.INFO)
main(snakemake)
