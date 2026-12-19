"""Profile frozen development errors and explain the fixed linear reference."""

import hashlib
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
import numpy as np
import pandas as pd
from scipy.special import expit

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from linear_attribution import explain
from paired_brier import read_development, read_probabilities


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(sm):
    logging.basicConfig(filename=sm.log[0], filemode="w", level=logging.INFO)
    frozen = sm.params.frozen
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items() if k != "predictions"}
    for key, expected in [("development", frozen["development"]), ("matrix", frozen["matrices"]["FS07"]),
                          ("calibration", sm.params.calibration_hash)]:
        if tags[f"sha256.{key}"] != expected:
            raise ValueError(f"Changed input: {key}")
    dev = read_development(sm.input.development)
    x = np.load(sm.input.matrix, mmap_mode="r")[dev.row_index.to_numpy()]
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    names = list(sm.params.descriptors)
    n = len(names)
    source = pd.read_csv(sm.input.calibration, sep="\t").set_index(
        ["model", "representation"], verify_integrity=True)
    profiles, probabilities = [], {}
    for (model, rep), path in zip(sm.params.grid, sm.input.predictions, strict=True):
        row = source.loc[model, rep]
        if digest(path) != row.oof_sha256:
            raise ValueError(f"Changed OOF file: {model}/{rep}")
        tags[f"source.{model}.{rep}"] = row.source_run_id
        tags[f"sha256.{model}.{rep}"] = row.oof_sha256
        p = read_probabilities(path, dev)
        probabilities[model, rep] = p
        positive = p >= sm.params.settings["threshold"]
        for label, mask in {"TP": positive & (y == 1), "FP": positive & (y == 0),
                            "TN": ~positive & (y == 0), "FN": ~positive & (y == 1)}.items():
            for j, name in enumerate(names):
                q = np.quantile(x[mask, j], [.25, .5, .75]) if mask.any() else [np.nan] * 3
                profiles.append(dict(model=model, representation=rep, outcome=label, n=mask.sum(),
                                     descriptor=name, q25=q[0], median=q[1], q75=q[2]))

    expected = probabilities["logistic", "FS07"]
    tolerance = 1e-8
    values, base, error = explain(x, y, folds, expected, sm.params.settings, tolerance)
    reconstructed = expit(base + values.sum(axis=1))
    if values.shape != x.shape or not np.allclose(reconstructed, expected, atol=tolerance, rtol=0):
        raise ValueError("SHAP reconstruction does not reproduce frozen predictions")
    names += [f"Morgan_{bit:04d}" for bit in range(x.shape[1] - n)]
    summary = pd.DataFrame(dict(feature=names, mean_abs_shap=np.abs(values).mean(axis=0),
                                mean_shap_positive_label=values[y == 1].mean(axis=0),
                                mean_shap_negative_label=values[y == 0].mean(axis=0)))
    for fold in np.unique(folds):
        summary[f"mean_abs_fold_{fold}"] = np.abs(values[folds == fold]).mean(axis=0)
    summary.sort_values("mean_abs_shap", ascending=False, kind="stable").to_csv(
        sm.output.shap, sep="\t", index=False)
    pd.DataFrame(profiles).to_csv(sm.output.errors, sep="\t", index=False)
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    mlflow.set_experiment(sm.params.experiment)
    with mlflow.start_run(run_name="development-linear-shap-errors", tags=tags) as run:
        mlflow.log_params(dict(background="outer training mean", scale="log odds",
                               tolerance=tolerance, n=len(y), representation="FS07"))
        mlflow.log_metrics(dict(max_replay_error=float(error),
                                max_reconstruction_error=float(np.max(np.abs(reconstructed-expected)))))
        for path in (sm.output.shap, sm.output.errors):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                           artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError(f"Artifact mismatch: {path}")
    logging.info("Verified replay and artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
