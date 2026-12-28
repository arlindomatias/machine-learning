"""Summarize frozen, grouped out-of-fold probabilities without recalibrating."""

import hashlib
import logging
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from calibration_metrics import diagnose


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def predictions(path, dev, expected):
    if digest(path) != expected:
        raise ValueError(f"Prediction SHA-256 mismatch: {path}")
    df = pd.read_csv(path, sep="\t", converters={"probability": float})
    df = df.set_index("structure_id", verify_integrity=True)
    if not df.index.sort_values().equals(dev.index.sort_values()):
        raise ValueError(f"Development ID mismatch: {path}")
    df = df.loc[dev.index]
    if not df.y.equals(dev.y) or not df.fold.equals(dev.scaffold_fold):
        raise ValueError(f"Label or fold mismatch: {path}")
    return df.probability.to_numpy()


# <figure name="reliability">
def reliability(summary, bins, cfg, output):
    models = summary.model.unique()
    reps = summary.representation.unique()
    fig, axes = plt.subplots(len(models), len(reps), sharex=True, sharey=True,
                             figsize=(13, 16), squeeze=False)
    fig.subplots_adjust(top=.90, bottom=.07, left=.12, right=.98, wspace=.12, hspace=.20)
    fig.text(.04, .963, "BBB+ probability calibration", fontsize=21, weight="bold")
    fig.text(.04, .937, "Scaffold CV  /  Development only     •     Circle area reflects bin size"
             "     •     Dashed line: perfect calibration", fontsize=12)
    # Circle area carried the bin size with nothing to read it against, so a reader could not
    # tell a point built on three structures from one built on sixty. Three reference circles,
    # drawn with the same rule as the data, make the scale legible.
    references = [10, 100, 1000]
    fig.legend(handles=[plt.scatter([], [], s=5 + .31 * n, color="#116c87", alpha=.8,
                                    linewidth=.5, edgecolor="white", label=f"{n:,} structures")
                        for n in references],
               title="Bin size", loc="upper right", bbox_to_anchor=(.995, 1.0), ncol=3,
               fontsize=10, title_fontsize=10, columnspacing=1.6, borderpad=.7,
               handletextpad=1.2, frameon=False)
    for i, model in enumerate(models):
        for j, rep in enumerate(reps):
            ax = axes[i, j]
            data = bins[(bins.model == model) & (bins.representation == rep) & (bins.n > 0)]
            ece = summary.loc[(summary.model == model) & (summary.representation == rep), "ece"].item()
            ax.plot([0, 1], [0, 1], ls="--", color="#939fa9", lw=1)
            ax.scatter(data.mean_probability, data.observed_rate, s=5 + .31 * data.n,
                       color="#116c87", alpha=.8, linewidth=.5, edgecolor="white", zorder=3)
            ax.text(.04, .87, f"ECE {ece:.3f}", transform=ax.transAxes, fontsize=10)
            ax.set(xlim=(-.05, 1.05), ylim=(-.05, 1.05), xticks=[0, .5, 1], yticks=[0, .5, 1])
            ax.set_aspect("equal")
            ax.spines[["top", "right"]].set_visible(False)
            if i == 0:
                ax.set_title(rep, fontsize=13, weight="bold", pad=10)
            if j == 0:
                ax.set_ylabel(cfg["labels"][model], fontsize=11, labelpad=10)
    fig.supylabel("Observed BBB+ fraction", x=.02)
    fig.supxlabel("Mean predicted probability of BBB+", y=.025)
    fig.savefig(output, dpi=150)
    plt.close(fig)
# </figure>


def main(sm):
    logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
    cfg, frozen = sm.params.settings, sm.params.frozen
    if digest(sm.input.development) != frozen["development"]:
        raise ValueError("Development manifest changed")
    dev = pd.read_csv(sm.input.development, sep="\t").set_index("structure_id", verify_integrity=True)
    y = dev.y.to_numpy()
    base = pd.read_csv(sm.input.baseline, sep="\t")
    base = base.loc[base.design == "scaffold"].rename(columns={"parent_run_id": "run_id",
                                                               "brier": "brier_score"})
    nested = pd.read_csv(sm.input.nested, sep="\t")
    upstream = pd.concat([base, nested]).set_index(["model", "representation"], verify_integrity=True)
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    summaries, intervals = [], []
    for (model, rep), path in zip(sm.params.grid, sm.input.predictions, strict=True):
        row = upstream.loc[(model, rep)]
        run = mlflow.get_run(row.run_id)
        params, tags = run.data.params, run.data.tags
        baseline = model in cfg["baseline_models"]
        dev_key = "dataset.development.sha256" if baseline else "development_sha256"
        if (run.info.status != "FINISHED" or run.info.lifecycle_stage != "active"
                or run.info.experiment_id != exp.experiment_id or tags[dev_key] != frozen["development"]
                or params["model"] != model or params["representation"] != rep
                or (baseline and params["design"] != "scaffold")):
            raise ValueError(f"Source run mismatch: {row.run_id}")
        expected = frozen["predictions"][f"{model}_{rep}"] if baseline else tags["oof_sha256"]
        p = predictions(path, dev, expected)
        if not np.allclose([row.brier_score, run.data.metrics["brier_score"]],
                           np.mean((y-p)**2), atol=1e-12, rtol=0):
            raise ValueError(f"Brier disagreement: {row.run_id}")
        values, bins = diagnose(y, p, cfg["n_bins"], cfg["epsilon"])
        for count in cfg["sensitivity_bins"]:
            values[f"ece_{count}"] = diagnose(y, p, count, cfg["epsilon"])[0]["ece"]
        summaries.append(dict(model=model, representation=rep, **values,
                              source_run_id=row.run_id, oof_sha256=expected))
        intervals.extend(dict(model=model, representation=rep, **b) for b in bins)
    summary = pd.DataFrame(summaries)
    bins = pd.DataFrame(intervals)
    summary.to_csv(sm.output.table, sep="\t", index=False, na_rep="NA")
    bins.to_csv(sm.output.bins, sep="\t", index=False, na_rep="NA")
    reliability(summary, bins, cfg, sm.output.plot)
    tags = {f"sha256.{key}": digest(sm.input[key]) for key in
            ("development", "baseline", "nested", "settings", "helper", "code", "lock")}
    with mlflow.start_run(experiment_id=exp.experiment_id, run_name="development-calibration",
                          tags=tags) as run:
        mlflow.log_params(dict(n_bins=cfg["n_bins"], binning="equal_width",
                               sensitivity_bins=cfg["sensitivity_bins"], epsilon=cfg["epsilon"],
                               procedures=len(summary), n_development=len(dev)))
        for path in (sm.output.table, sm.output.bins, sm.output.plot):
            mlflow.log_artifact(path)
    logging.info("Verified %d OOF inputs; diagnostics run %s", len(summary), run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
