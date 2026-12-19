"""Describe development risk by training similarity and prediction confidence."""

import hashlib
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from applicability_metrics import nearest_similarity, summarize
from paired_brier import read_development, read_probabilities


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# <figure name="applicability">
def draw(table, labels, output):
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    for ax, (axis, title) in zip(axes, [("similarity", "Minimum training similarity"),
                                       ("confidence", "Minimum predicted confidence")]):
        data = table.loc[(table.axis == axis) & (table.n > 0)]
        for (model, rep), rows in data.groupby(["model", "representation"], sort=False):
            ax.plot(100 * rows.coverage, rows.brier_score, "o-", ms=5,
                    label=f"{labels[model]} / {rep}")
        ax.set(title=title, xlabel="Development structures retained (%)", xlim=(-3, 103))
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="y", alpha=.25)
    axes[0].set_ylabel("Brier score on retained structures")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False)
    fig.suptitle("Scaffold validation: coverage and probability error", weight="bold")
    fig.tight_layout(rect=(0, .09, 1, .97))
    fig.savefig(output, dpi=160)
    plt.close(fig)
# </figure>


def main(sm):
    logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
    cfg, frozen = sm.params.settings, sm.params.frozen
    fp = cfg["fingerprint"]
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items() if k != "predictions"}
    for key, expected in [("development", frozen["development"]), ("matrix", frozen["matrices"][fp]),
                          ("calibration", cfg["calibration_sha256"])]:
        if tags[f"sha256.{key}"] != expected:
            raise ValueError(f"Changed frozen input: {key}")
    dev = read_development(sm.input.development)
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    matrix = np.load(sm.input.matrix, mmap_mode="r")
    similarity = nearest_similarity(matrix[dev.row_index.to_numpy()], folds)
    if np.any(similarity >= 1):
        raise ValueError("Identical fingerprint across frozen folds")
    source = pd.read_csv(sm.input.calibration, sep="\t").set_index(
        ["model", "representation"], verify_integrity=True)
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    summaries, bands = [], []
    for (model, rep), path in zip(sm.params.grid, sm.input.predictions, strict=True):
        row = source.loc[model, rep]
        run = mlflow.get_run(row.source_run_id)
        if (digest(path) != row.oof_sha256 or run.info.status != "FINISHED"
                or run.info.lifecycle_stage != "active" or run.info.experiment_id != exp.experiment_id
                or run.data.params["model"] != model or run.data.params["representation"] != rep):
            raise ValueError(f"Invalid prediction source: {model}/{rep}")
        tags[f"source.{model}.{rep}"] = row.source_run_id
        tags[f"sha256.{model}.{rep}"] = row.oof_sha256
        p = read_probabilities(path, dev)
        if not np.isclose(np.mean((p-y)**2), row.brier_score, atol=1e-12, rtol=0):
            raise ValueError("Frozen Brier mismatch")
        curve = summarize(y, p, similarity, folds, cfg["cutoffs"])
        summaries.append(curve.assign(model=model, representation=rep))
        edges = cfg["similarity_edges"]
        for lo, hi in zip(edges[:-1], edges[1:]):
            mask = (similarity >= lo) & (similarity < hi)
            bands.append(dict(model=model, representation=rep, lower=lo, upper=hi,
                              n=int(mask.sum()), n_positive=int(y[mask].sum()),
                              n_negative=int((1-y[mask]).sum()), n_folds=len(np.unique(folds[mask])),
                              brier_score=np.mean((p[mask]-y[mask])**2) if mask.any() else np.nan,
                              error_rate=np.mean((p[mask] >= .5) != y[mask]) if mask.any() else np.nan))
    table = pd.concat(summaries, ignore_index=True)
    table.to_csv(sm.output.table, sep="\t", index=False)
    pd.DataFrame(bands).to_csv(sm.output.bands, sep="\t", index=False)
    draw(table, sm.params.labels, sm.output.plot)
    with mlflow.start_run(experiment_id=exp.experiment_id, run_name="development-applicability",
                          tags=tags) as run:
        mlflow.log_params(dict(fingerprint=fp, similarity="maximum training Tanimoto",
                               confidence="max(p,1-p)", n=len(dev), threshold=.5,
                               cutoffs=cfg["cutoffs"], similarity_edges=cfg["similarity_edges"]))
        mlflow.log_metric("median_similarity", float(np.median(similarity)))
        for path in (sm.output.table, sm.output.bands, sm.output.plot):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                           artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError(f"Artifact mismatch: {path}")
    logging.info("Verified artifacts for %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
