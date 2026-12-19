"""Evaluate predicted-class filters against frozen symmetric controls."""

import hashlib
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from applicability_metrics import nearest_similarity
from asymmetric_metrics import evaluate_asymmetric
from paired_brier import read_development, read_probabilities


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_artifact(run_id, path):
    with TemporaryDirectory() as tmp:
        copy = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=Path(path).name,
                                                   dst_path=tmp)
        if digest(copy) != digest(path):
            raise ValueError(f"MLflow artifact mismatch: {path}")


def check_grid(table, reference, levels):
    """Check both diagonal metrics and the class-specific counts off diagonal."""
    pos, neg = "min_positive_confidence", "min_negative_confidence"
    keys = ["model", "representation", "min_similarity"]
    if "fold" in table:
        keys.append("fold")
        table["fold"] = table.fold.astype(int)
    ref = pd.read_csv(reference, sep="\t").set_index(keys + ["min_confidence"], verify_integrity=True)
    diagonal = table.loc[table[pos] == table[neg]].drop(columns=neg).rename(columns={pos: "min_confidence"})
    observed = diagonal.set_index(keys + ["min_confidence"], verify_integrity=True)
    pd.testing.assert_frame_equal(observed.sort_index(), ref.sort_index(), check_dtype=False,
                                  check_like=True, atol=1e-12, rtol=0)
    if len(table) != len(ref) * len(levels) or table.duplicated(keys + [pos, neg]).any():
        raise ValueError("Incomplete asymmetric grid")
    for cutoff, counts in [(pos, ["tp", "fp"]), (neg, ["tn", "fn"])]:
        index = pd.MultiIndex.from_frame(table[keys + [cutoff]])
        expected = ref.loc[index, counts].to_numpy()
        if not np.array_equal(table[counts].to_numpy(), expected):
            raise ValueError(f"Unexpected cross-class effect for {cutoff}")


def main(sm):
    logging.basicConfig(filename=sm.log[0], filemode="w", level=logging.INFO)
    cfg = sm.params.settings
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(sm.params.source)
    if (source.info.experiment_id != exp.experiment_id or source.info.status != "FINISHED"
            or source.info.lifecycle_stage != "active"):
        raise ValueError("Invalid symmetric reference run")
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items() if k != "predictions"}
    for name in ("development", "matrix", "helper", "similarity", "reader", "settings", "lock"):
        key = f"sha256.{name}"
        if tags[key] != source.data.tags[key]:
            raise ValueError(f"Changed symmetric input: {name}")
    for path in (sm.input.pooled, sm.input.folds):
        verify_artifact(source.info.run_id, path)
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
        frame = evaluate_asymmetric(dev.y.to_numpy(), read_probabilities(path, dev), similarity,
                                    folds, cfg["similarity"], cfg["confidence"])
        frames.append(frame.assign(model=model, representation=rep))
    table = pd.concat(frames, ignore_index=True)
    pooled = table.loc[table.scope == "pooled"].drop(columns=["scope", "fold"])
    by_fold = table.loc[table.scope == "fold"].drop(columns="scope")
    check_grid(pooled, sm.input.pooled, cfg["confidence"])
    check_grid(by_fold, sm.input.folds, cfg["confidence"])
    pooled.to_csv(sm.output.pooled, sep="\t", index=False)
    by_fold.to_csv(sm.output.folds, sep="\t", index=False)
    tags["source.symmetric"] = source.info.run_id
    with mlflow.start_run(run_name="development-asymmetric-abstention",
                          experiment_id=exp.experiment_id, tags=tags) as run:
        mlflow.log_params(dict(similarity=cfg["similarity"], confidence_per_prediction=cfg["confidence"],
                               threshold=.5, n=len(dev)))
        for path in (sm.output.pooled, sm.output.folds):
            mlflow.log_artifact(path)
            verify_artifact(run.info.run_id, path)
    logging.info("Verified controls, confusion counts and artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
