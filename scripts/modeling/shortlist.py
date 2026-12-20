"""Consolidate strict development procedures without ranking or fitting them."""

import hashlib
import logging
import sys
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from paired_brier import bootstrap_differences, read_development, read_probabilities, scaffold_components


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(sm):
    frozen = sm.params.frozen
    tags = {}
    paths = dict(zip(sm.params.matrix_names, sm.input.matrices, strict=True))
    for name, expected in {**sm.params.hashes, "development": frozen["development"],
                           "index": frozen["index"], **frozen["matrices"]}.items():
        if digest(paths[name] if name in paths else sm.input[name]) != expected:
            raise ValueError(f"Changed input: {name}")
        tags[f"sha256.{name}"] = expected
    for name in ("code", "settings", "helper", "lock"):
        tags[f"sha256.{name}"] = digest(sm.input[name])
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False)
    groups = scaffold_components(dev, index, (np.load(p, mmap_mode="r") for p in sm.input.matrices))
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    keys = ["model", "representation"]
    base = pd.read_csv(sm.input.baseline, sep="\t")
    base = base[(base.design == "scaffold") & (base.scope == "pooled")]
    nested = pd.read_csv(sm.input.nested, sep="\t")
    metrics = pd.concat([base, nested]).set_index(keys, verify_integrity=True)
    calibration = pd.read_csv(sm.input.calibration, sep="\t").set_index(keys, verify_integrity=True)
    expansion = pd.read_csv(sm.input.expansion, sep="\t").set_index(keys, verify_integrity=True)
    fields = ["n", "brier_score", "roc_auc", "average_precision", "mcc", "f1", "sensitivity",
              "specificity", "tn", "fp", "fn", "tp"]
    diagnostics = ["log_loss", "ece", "ece_5", "ece_20", "calibration_intercept",
                   "calibration_slope", "n_wrong_extremes", "source_run_id", "oof_sha256"]
    rows, losses = [], []
    for pair, path in zip(sm.params.grid, sm.input.predictions, strict=True):
        pair = tuple(pair)
        scores, cal, sensitivity = metrics.loc[pair], calibration.loc[pair], expansion.loc[pair]
        if digest(path) != cal.oof_sha256 or sensitivity.strict_run != cal.source_run_id:
            raise ValueError(f"Source mismatch for {pair}")
        p = read_probabilities(path, dev)
        loss = (p - y) ** 2
        cm = confusion_matrix(y, p >= sm.params.threshold, labels=[0, 1]).ravel()
        if (not np.array_equal(cm, scores[["tn", "fp", "fn", "tp"]].to_numpy())
                or not np.allclose([scores.brier_score, cal.brier_score, sensitivity.strict_brier_score],
                                   loss.mean(), rtol=0, atol=1e-12)):
            raise ValueError(f"Frozen predictions do not reproduce {pair}")
        tags["source." + pair[0]] = cal.source_run_id
        fold_scores = [loss[folds == f].mean() for f in np.unique(folds)]
        rows.append(dict(model=pair[0], representation=pair[1], threshold=sm.params.threshold,
                         **scores[fields].to_dict(), **cal[diagnostics].to_dict(),
                         fold_min_brier=min(fold_scores), fold_max_brier=max(fold_scores),
                         expanded_minus_strict_brier=sensitivity.delta_brier,
                         expansion_ci_lower=sensitivity.ci_lower, expansion_ci_upper=sensitivity.ci_upper))
        losses.append(loss)

    pairs = list(combinations(range(len(rows)), 2))
    changes = np.column_stack([losses[i] - losses[j] for i, j in pairs])
    cfg = sm.params.bootstrap
    delta, (low, high) = bootstrap_differences(changes, groups, folds, cfg["seed"],
                                               cfg["replicates"], cfg["confidence"])
    names = ["_".join(pair) for pair in sm.params.grid]
    if names.count(cfg["reference"]) != 1:
        raise ValueError("Expected exactly one frozen reference in the shortlist")
    reference = names.index(cfg["reference"])
    contrasts = []
    for k, (i, j) in enumerate(pairs):
        if reference in (i, j):
            candidate = j if i == reference else i
            original = metrics.loc[tuple(sm.params.grid[candidate])]
            # Historical contrasts always subtract the reference.
            observed = ([-delta[k], -high[k], -low[k]] if i == reference
                        else [delta[k], low[k], high[k]])
            if not np.allclose(observed,
                               [original.delta_brier, original.ci_lower, original.ci_upper],
                               atol=1e-12, rtol=0):
                raise ValueError("Bootstrap does not reproduce reviewed reference contrast")
        contrasts.append(dict(first=names[i], second=names[j], brier_first_minus_second=delta[k],
                              ci_lower=low[k], ci_upper=high[k]))
    pd.DataFrame(rows).to_csv(sm.output.table, sep="\t", index=False)
    pd.DataFrame(contrasts).to_csv(sm.output.contrasts, sep="\t", index=False)
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    mlflow.set_experiment(sm.params.experiment)
    with mlflow.start_run(run_name="strict-development-shortlist", tags=tags) as run:
        mlflow.log_params(dict(n=len(y), groups=len(set(groups)), threshold=sm.params.threshold,
                               seed=cfg["seed"], replicates=cfg["replicates"], confidence=cfg["confidence"]))
        for path in (sm.output.table, sm.output.contrasts):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                           artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError(f"Artifact mismatch: {path}")
    logging.info("Verified both artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


logging.basicConfig(filename=snakemake.log[0], filemode="w", level=logging.INFO)
main(snakemake)
