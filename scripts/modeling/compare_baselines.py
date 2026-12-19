"""Compare out-of-fold predictions without reading final holdout records."""

import hashlib
import json
import logging
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score, brier_score_loss, confusion_matrix,
    precision_recall_curve, roc_auc_score, roc_curve,
)


def read_predictions(path, dev, design):
    frame = pd.read_csv(path, sep="\t").set_index("structure_id", verify_integrity=True)
    if not frame.index.sort_values().equals(dev.index.sort_values()):
        raise ValueError(f"Unexpected development membership: {path}")
    frame = frame.loc[dev.index]
    if not frame.y.equals(dev.y) or not frame.fold.equals(dev[f"{design}_fold"]):
        raise ValueError(f"Labels or folds changed: {path}")
    if not frame.probability.between(0, 1).all():
        raise ValueError(f"Invalid probabilities: {path}")
    return frame.probability.to_numpy()


# <figure name="baseline_comparison">
def compare(design, dev, paths, models, representations, bins, output):
    y = dev.y.to_numpy()
    fig, axes = plt.subplots(len(models), 4, figsize=(15, 3.7 * len(models)),
                             squeeze=False, layout="constrained",
                             gridspec_kw={"width_ratios": [1, 1, 1, 1.4]})
    fig.suptitle(f"Development only   /   {design.capitalize()} grouped CV   /   "
                 f"{len(y):,} out-of-fold predictions per model", fontsize=15)
    rows = []
    for model, (roc, pr, cal, table) in zip(models, axes):
        roc.plot([0, 1], [0, 1], "--", color="0.65")
        pr.axhline(y.mean(), ls="--", color="0.65")
        cal.plot([0, 1], [0, 1], "--", color="0.65")
        counts = []
        for rep in representations:
            p = read_predictions(paths[design, model, rep], dev, design)
            fpr, tpr, _ = roc_curve(y, p)
            precision, recall, _ = precision_recall_curve(y, p)
            obs, pred = calibration_curve(y, p, n_bins=bins, strategy="quantile")
            roc.plot(fpr, tpr, label=rep)
            pr.step(recall, precision, where="post")
            cal.plot(pred, obs, "o-", ms=4)
            tn, fp, fn, tp = confusion_matrix(y, p >= 0.5, labels=[0, 1]).ravel()
            counts.append([rep, tn, fp, fn, tp])
            rows.append(dict(design=design, model=model, representation=rep,
                             brier=brier_score_loss(y, p), roc_auc=roc_auc_score(y, p),
                             average_precision=average_precision_score(y, p),
                             tn=tn, fp=fp, fn=fn, tp=tp))
        for ax, title, x, ylabel in (
                (roc, "ROC", "False positive rate", "Sensitivity"),
                (pr, "Precision–recall", "Recall", "Precision"),
                (cal, "Calibration", "Predicted probability", "Observed fraction")):
            ax.set(xlim=(-.02, 1.02), ylim=(-.02, 1.02), xlabel=x, ylabel=ylabel)
            ax.set_title(f"{model}  /  {title}", loc="left", fontsize=11)
            ax.spines[["right", "top"]].set_visible(False)
        roc.legend(fontsize=8, loc="lower right", ncol=2)
        table.axis("off")
        table.set_title("Confusion counts  /  threshold 0.5", fontsize=11)
        tab = table.table(cellText=counts, colLabels=["Set", "TN", "FP", "FN", "TP"],
                          cellLoc="center", loc="center", edges="horizontal")
        tab.scale(1, 1.7)
    fig.savefig(output, dpi=150)
    plt.close(fig)
    return rows
# </figure>


def main(sm):
    logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
    cfg = sm.params.comparison
    dev_path = Path(sm.input.development)
    if hashlib.sha256(dev_path.read_bytes()).hexdigest() != cfg["frozen_development_sha256"]:
        raise ValueError("Development manifest differs from the approved split")
    dev = pd.read_csv(dev_path, sep="\t").set_index("structure_id", verify_integrity=True)
    paths = dict(zip(map(tuple, sm.params.combinations), sm.input.predictions, strict=True))
    rows = []
    for design, output in zip(cfg["designs"], sm.output.plots, strict=True):
        rows.extend(compare(design, dev, paths, cfg["models"], sm.params.representations,
                            cfg["calibration_bins"], output))
    scores = pd.DataFrame(rows)
    metrics = pd.concat([pd.read_csv(p, sep="\t") for p in sm.input.metrics], ignore_index=True)
    keys = ["design", "model", "representation"]
    pooled = metrics.loc[metrics.scope == "pooled"].set_index(keys, verify_integrity=True)
    for row, receipt in zip(rows, sm.input.receipts, strict=True):
        run_info = json.loads(Path(receipt).read_text())
        key = tuple(row[k] for k in keys)
        if key != tuple(run_info[k] for k in keys):
            raise ValueError(f"Run receipt does not match {key}")
        for metric in ("brier", "roc_auc", "average_precision", "tn", "fp", "fn", "tp"):
            col = "brier_score" if metric == "brier" else metric
            if not np.isclose(row[metric], pooled.loc[key, col], rtol=0, atol=1e-12):
                raise ValueError(f"OOF mismatch for {key}: {metric}")
    scores["parent_run_id"] = [json.loads(Path(p).read_text())["parent_run_id"]
                               for p in sm.input.receipts]
    scores.to_csv(sm.output.summary, sep="\t", index=False)
    metrics.to_csv(sm.output.metrics, sep="\t", index=False)
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    mlflow.set_experiment(cfg["experiment"])
    with mlflow.start_run(run_name="development-comparison", tags={"purpose": "cv-summary"}) as run:
        mlflow.log_params({"calibration_bins": cfg["calibration_bins"], "binning": "quantile",
                           "development_sha256": cfg["frozen_development_sha256"]})
        for path in [*sm.output.plots, sm.output.summary, sm.output.metrics]:
            mlflow.log_artifact(path)
        Path(sm.output.receipt).write_text(run.info.run_id + "\n")
        logging.info("Comparison run %s", run.info.run_id)


main(snakemake)
