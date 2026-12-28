"""Compare importance ranks within feature sets and archive aggregate diagnostics."""

import hashlib
import logging
import subprocess
import sys
import textwrap
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from verify_nested import provenance_tags


def rank(frame, value):
    ordered = frame.sort_values([value, "bit"], ascending=[False, True])
    return pd.Series(np.arange(1, len(ordered) + 1), index=ordered.bit)


# <figure name="importance_ranks">
def draw(comparisons, limit, path, labels):
    """`labels` maps each panel title to a bit -> row label mapping.

    The rows used to be bare indices, so a reader could not tell what MACCS key 146 or Morgan
    bit 807 stands for without opening another file. The MACCS definitions come from the
    dictionary the project already writes; a Morgan bit has no name, so its label carries the
    number of distinct substructures folded into it, which is the thing worth knowing.
    """
    fig, axes = plt.subplots(1, 2, figsize=(13, 8))
    for ax, (title, ranks) in zip(axes, comparisons.items(), strict=True):
        shown = ranks[ranks.min(axis=1) <= limit].sort_values(list(ranks.columns))
        ax.set_ylim(len(shown) - .5, -.5)
        ax.set_xlim(-.5, 1.5)
        for i, values in enumerate(shown.to_numpy()):
            for j, value in enumerate(values):
                color = "#166661" if value <= limit else "#e9eef2"
                ax.add_patch(plt.Rectangle((j-.495, i-.47), .99, .94, color=color))
                ax.text(j, i, str(value), ha="center", va="center",
                        color="white" if value <= limit else "#26384a")
        ax.set_yticks(range(len(shown)), [labels[title][bit] for bit in shown.index], fontsize=8)
        ax.set_xticks([0, 1], shown.columns)
        ax.xaxis.tick_top()
        ax.tick_params(length=0, pad=6)
        ax.spines[:].set_visible(False)
        ax.set_title(title, loc="left", pad=16, weight="bold")
    fig.suptitle(f"Development importance ranks  /  Top {limit} in either procedure", weight="bold")
    fig.text(.5, .018, "Tree SHAP: forest probability    •    Linear SHAP: log odds    •    SVM: Brier increase",
             ha="center")
    fig.tight_layout(rect=(0, .04, 1, .96), w_pad=3)
    fig.savefig(path, dpi=150)
    plt.close(fig)
# </figure>


def main(sm):
    cfg = sm.params.settings
    tags = provenance_tags([*sm.input.provenance, sm.input.settings, sm.input.dictionary,
                            sm.input.morgan, sm.input.replay])
    if tags["sha256.morgan_bits.tsv"] != cfg["morgan_sha256"]:
        raise ValueError("Morgan attribution summary changed")
    keys = pd.read_csv(sm.input.dictionary, sep="\t", keep_default_na=False)
    trees = pd.read_csv(sm.input.trees, sep="\t")
    forests = {}
    for model, label in [("extra", "Extra Trees"), ("rf", "Random Forest")]:
        forests[label] = rank(trees[trees.model == model], "mean_abs_shap")
    tree_ranks = pd.DataFrame(forests)
    if set(tree_ranks.index) != set(keys.bit) or tree_ranks.isna().any().any():
        raise ValueError("MACCS keys differ across procedures")
    trees = trees.merge(keys, on="bit", validate="many_to_one")
    trees.sort_values(["model", "mean_abs_shap", "bit"], ascending=[True, False, True]).to_csv(
        sm.output.trees, sep="\t", index=False)
    svm = pd.read_csv(sm.input.svm, sep="\t")
    morgan = pd.read_csv(sm.input.morgan, sep="\t")
    if set(svm.bit) != set(morgan.bit):
        raise ValueError("Morgan bits differ across procedures")
    svm = svm.merge(morgan, on="bit", validate="one_to_one").rename(
        columns={"mean_abs_shap": "logistic_mean_abs_shap"})
    svm.sort_values(["mean_delta_brier", "bit"], ascending=[False, True]).to_csv(
        sm.output.svm, sep="\t", index=False)
    bit_ranks = pd.DataFrame({"SVM": rank(svm, "mean_delta_brier"),
                              "Logistic": rank(svm, "logistic_mean_abs_shap")})
    limit = cfg["top_features"]
    definitions = dict(zip(keys.bit, keys.definition))
    folded = dict(zip(svm.bit, svm.n_identifiers))
    labels = {
        "MACCS key": {bit: f"{bit}  {textwrap.shorten(definitions[bit], 58, placeholder=' ...')}"
                      for bit in tree_ranks.index},
        "Morgan bit": {bit: f"{bit}  ({folded[bit]} substructures folded)"
                       for bit in bit_ranks.index},
    }
    draw({"MACCS key": tree_ranks, "Morgan bit": bit_ranks}, limit, sm.output.plot, labels)
    replay = pd.read_csv(sm.input.replay, sep="\t")
    for model, rows in replay.groupby("model"):
        tags[f"source.{model}"] = rows.source_run.unique().item()
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    mlflow.set_experiment(sm.params.experiment)
    with mlflow.start_run(run_name="strict-nonlinear-interpretation", tags=tags) as run:
        mlflow.log_params(dict(top_features=limit, repeats=cfg["repeats"], seed=cfg["permutation_seed"],
                               tolerance=cfg["tolerance"], tree_scale="uncalibrated probability",
                               svm_measure="permuted minus observed calibrated Brier"))
        mlflow.log_metrics(dict(max_replay_error=replay.max_probability_error.max(),
                                max_tree_residual=replay.max_tree_additivity_error.max(),
                                shared_maccs=int((tree_ranks <= limit).all(axis=1).sum()),
                                shared_morgan=int((bit_ranks <= limit).all(axis=1).sum())))
        for path in (sm.input.dictionary, sm.input.replay, sm.output.trees, sm.output.svm, sm.output.plot):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                                                           artifact_path=Path(path).name, dst_path=tmp)
                with open(copy, "rb") as a, open(path, "rb") as b:
                    if hashlib.file_digest(a, "sha256").digest() != hashlib.file_digest(b, "sha256").digest():
                        raise ValueError(f"Artifact mismatch: {path}")
    logging.info("Verified interpretation artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


logging.basicConfig(filename=snakemake.log[0], filemode="w", level=logging.INFO)
main(snakemake)
