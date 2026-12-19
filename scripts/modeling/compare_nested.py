"""Audit the nested predictions and compare fixed OOF losses to a frozen reference."""

import hashlib
import json
import sys
from pathlib import Path

import mlflow
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

root = Path(snakemake.scriptdir)
sys.path[:0] = [str(root), str(root.parent / "acquisition")]
from paired_brier import (bootstrap_differences, read_development, read_probabilities,
                          scaffold_components)
from phase2_io import rule_log
from verify_nested import provenance_tags, verify_metrics, verify_search


def check(path, expected):
    with Path(path).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Input digest mismatch: {path}")


# <figure name="nested_comparison">
def plot_comparison(table, reference, threshold, confidence, output):
    ordered = table.sort_values("brier_score").reset_index(drop=True)
    fig, (delta, rates) = plt.subplots(1, 2, figsize=(11, 8), sharey=True,
                                      gridspec_kw={"width_ratios": [1.5, 1]})
    fig.subplots_adjust(left=.19, right=.96, top=.83, bottom=.15, wspace=.12)
    fig.text(.035, .95, "BBB classification  /  Scaffold validation", size=18, weight="bold")
    fig.text(.035, .91, f"Cross-validated development predictions only   •   "
             f"{int(reference.n):,} structures   •   Reference: {ordered.reference.iloc[0]}", size=11)
    delta.axvline(0, color="#505a66", linestyle="--", lw=1.2)
    names = {"rf": "Random Forest", "extra": "Extra Trees", "svm": "SVM", "xgb": "XGBoost"}
    labels = []
    for i, row in ordered.iterrows():
        labels.append(f"{names.get(row.model, row.model)}  {row.representation}")
        if i % 2 == 0:
            for ax in (delta, rates):
                ax.axhspan(i-.5, i+.5, color="#f0f4f7", zorder=-2)
        delta.plot([row.ci_lower, row.ci_upper], [i, i], color="#5686a5", lw=2)
        delta.scatter(row.delta_brier, i, color="#173f60", zorder=3, s=40)
    for column, color in (("specificity", "#b6531b"), ("sensitivity", "#006c63")):
        rates.axvline(reference[column], lw=1, ls="--", color=color)
        rates.scatter(ordered[column], ordered.index, color=color, label=column.capitalize())
    delta.set_yticks(ordered.index, labels)
    delta.set_ylim(len(labels)-.5, -.5)
    delta.set_title(f"Brier difference and {confidence:.0%} interval", loc="left")
    delta.set_xlabel("← Lower loss than reference       Higher loss →")
    rates.set_title(f"Classification at threshold {threshold:g}", loc="left")
    rates.set_xlim(0, 1.03)
    rates.xaxis.set_major_formatter(PercentFormatter(1))
    rates.legend(loc="upper center", bbox_to_anchor=(.5, -.055), ncol=2, frameon=False)
    for ax in (delta, rates):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6)
    fig.text(.035, .035, "Dashed lines: reference. Paired intervals condition on fixed predictions; "
             "no adjustment for multiple comparisons.", size=9)
    fig.savefig(output, dpi=160)
    plt.close(fig)
# </figure>


def compare(sm):
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    expected = provenance_tags(sm.input.provenance)
    frozen = sm.params.frozen
    cfg = sm.params.bootstrap
    ref = cfg["reference"]
    check(sm.input.development, frozen["development"])
    check(sm.input.index, frozen["index"])
    check(sm.input.reference, frozen["predictions"][ref])
    for rep, path in zip(sm.params.matrix_names, sm.input.matrices, strict=True):
        check(path, frozen["matrices"][rep])
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False)
    groups = scaffold_components(dev, index, (np.load(p, mmap_mode="r") for p in sm.input.matrices))
    folds = dev.scaffold_fold.to_numpy()
    if dev.groupby(groups).scaffold_fold.nunique().max() != 1:
        raise ValueError("Bootstrap group crosses folds")
    y = dev.y.to_numpy()
    reference_loss = (read_probabilities(sm.input.reference, dev) - y) ** 2
    metrics, differences = [], []
    for (model, rep), oof, table, receipt in zip(sm.params.grid, sm.input.predictions,
                                               sm.input.metrics, sm.input.receipts, strict=True):
        info = json.loads(Path(receipt).read_text())
        run = mlflow.get_run(info["parent_run_id"])
        verify_search(run, info, expected, sm.params.threshold, experiment.experiment_id)
        check(oof, run.data.tags["oof_sha256"])
        if (run.info.status != "FINISHED" or run.data.params["model"] != model
                or run.data.params["representation"] != rep
                or run.data.tags["development_sha256"] != frozen["development"]):
            raise ValueError(f"Run identity mismatch for {model}/{rep}")
        parsed = read_probabilities(oof, dev)
        # Preserve exact ties in rank metrics and scores on the threshold.
        p = pd.read_csv(oof, sep="\t", converters={"probability": float},
                        index_col="structure_id").loc[dev.index, "probability"].to_numpy()
        if not np.allclose(parsed, p, rtol=0, atol=1e-15):
            raise ValueError("Inconsistent OOF parsing")
        losses = (p - y) ** 2
        frame = pd.read_csv(table, sep="\t", dtype={"fold": str}, keep_default_na=False)
        if not frame.model.eq(model).all() or not frame.representation.eq(rep).all():
            raise ValueError("Unexpected candidate in metrics table")
        verify_metrics(run, info, frame, y, p, folds, sm.params.threshold)
        metrics.append(frame)
        differences.append(losses - reference_loss)
    delta, (lo, hi) = bootstrap_differences(np.column_stack(differences), groups, folds,
                                          cfg["seed"], cfg["replicates"], cfg["confidence"])
    all_rows = pd.concat(metrics, ignore_index=True)
    pooled = all_rows.loc[all_rows.scope == "pooled"].copy()
    pooled = pooled.assign(reference=ref, delta_brier=delta, ci_lower=lo, ci_upper=hi)
    pooled.sort_values("brier_score").to_csv(sm.output.table, sep="\t", index=False)
    all_rows.to_csv(sm.output.metrics, sep="\t", index=False)
    baseline = pd.read_csv(sm.input.baselines, sep="\t")
    mask = ((baseline.scope == "pooled") & (baseline.design == cfg["design"])
            & ((baseline.model + "_" + baseline.representation) == ref))
    if mask.sum() != 1 or not np.isclose(baseline[mask].iloc[0].brier_score, reference_loss.mean()):
        raise ValueError("Baseline summary differs from frozen predictions")
    plot_comparison(pooled, baseline[mask].iloc[0], sm.params.threshold, cfg["confidence"],
                    sm.output.plot)
    mlflow.set_experiment(sm.params.experiment)
    with mlflow.start_run(run_name="nested-development-comparison") as run:
        mlflow.log_params(dict(cfg))
        mlflow.set_tag("development_sha256", frozen["development"])
        mlflow.set_tags(expected)
        mlflow.log_artifact(sm.output.table)
        mlflow.log_artifact(sm.output.metrics)
        mlflow.log_artifact(sm.output.plot)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


with rule_log(snakemake.log[0]):
    compare(snakemake)
