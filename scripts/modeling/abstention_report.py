"""Cross similarity and confidence filters on reviewed development predictions."""

import hashlib
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from abstention_metrics import evaluate
from applicability_metrics import nearest_similarity
from paired_brier import read_development, read_probabilities


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_controls(table, reference):
    """Each one-dimensional control must reproduce the reviewed curve."""
    for row in table.loc[table.scope == "pooled"].itertuples():
        controls = []
        if row.min_similarity == 0:
            controls.append(("confidence", row.min_confidence))
        if row.min_confidence == .5:
            controls.append(("similarity", row.min_similarity))
        observed = [row.n_accepted, row.tp + row.fn, row.tn + row.fp, row.brier_accepted,
                    row.error_accepted, row.sensitivity, row.specificity]
        for axis, cutoff in controls:
            ref = reference.loc[row.model, row.representation, axis, cutoff]
            expected = [ref.n, ref.n_positive, ref.n_negative, ref.brier_score,
                        ref.error_rate, ref.sensitivity, ref.specificity]
            if not np.allclose(observed, expected, rtol=0, atol=1e-12, equal_nan=True):
                raise ValueError(f"Control mismatch: {row.model}, {axis}, {cutoff}")


def main(sm):
    logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
    cfg = sm.params.settings
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(cfg["source_run"])
    if (source.info.experiment_id != exp.experiment_id or source.info.status != "FINISHED"
            or source.info.lifecycle_stage != "active"):
        raise ValueError("Expected the reviewed applicability run")
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items() if k != "predictions"}
    for name, upstream in [("development", "development"), ("matrix", "matrix"),
                           ("similarity", "helper"), ("reader", "reader"), ("lock", "lock")]:
        if tags[f"sha256.{name}"] != source.data.tags[f"sha256.{upstream}"]:
            raise ValueError(f"Changed applicability input: {name}")
    if tags["sha256.reference"] != cfg["applicability_sha256"]:
        raise ValueError("Changed applicability reference")
    reference = pd.read_csv(sm.input.reference, sep="\t").set_index(
        ["model", "representation", "axis", "minimum"], verify_integrity=True)
    dev = read_development(sm.input.development)
    folds = dev.scaffold_fold.to_numpy()
    matrix = np.load(sm.input.matrix, mmap_mode="r")
    similarity = nearest_similarity(matrix[dev.row_index.to_numpy()], folds)
    frames = []
    for (model, rep), path in zip(sm.params.grid, sm.input.predictions, strict=True):
        key = f"sha256.{model}.{rep}"
        tags[key] = digest(path)
        if tags[key] != source.data.tags[key]:
            raise ValueError(f"Changed predictions: {model}/{rep}")
        p = read_probabilities(path, dev)
        frame = evaluate(dev.y.to_numpy(), p, similarity, folds, cfg["similarity"], cfg["confidence"])
        frames.append(frame.assign(model=model, representation=rep))
    table = pd.concat(frames, ignore_index=True)
    verify_controls(table, reference)
    pooled = table.loc[table.scope == "pooled"].drop(columns=["scope", "fold"])
    by_fold = table.loc[table.scope == "fold"].drop(columns="scope")
    keys = ["model", "representation", "min_similarity", "min_confidence"]
    counts = ["n_total", "n_accepted", "tp", "tn", "fp", "fn", "rejected_positive", "rejected_negative"]
    if not by_fold.groupby(keys)[counts].sum().equals(pooled.set_index(keys)[counts].sort_index()):
        raise ValueError("Fold totals disagree with pooled counts")
    pooled.to_csv(sm.output.pooled, sep="\t", index=False)
    by_fold.to_csv(sm.output.folds, sep="\t", index=False)
    tags["source.applicability"] = source.info.run_id
    with mlflow.start_run(run_name="development-abstention-grid", experiment_id=exp.experiment_id,
                          tags=tags) as run:
        mlflow.log_params(dict(similarity=cfg["similarity"], confidence=cfg["confidence"],
                               combination="inclusive AND", threshold=.5, n=len(dev)))
        for path in (sm.output.pooled, sm.output.folds):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                           artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError(f"Artifact mismatch: {path}")
    logging.info("Verified controls, fold totals and both artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
