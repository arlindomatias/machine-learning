"""Fail closed on mismatched nested search records, metrics or provenance."""

import hashlib
from pathlib import Path

import mlflow
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, matthews_corrcoef, roc_auc_score)


def provenance_tags(paths):
    expected = {}
    for path in paths:
        with open(path, "rb") as stream:
            expected[f"sha256.{Path(path).name}"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return expected


def verify_search(run, receipt, expected, threshold, experiment_id):
    if (run.info.lifecycle_stage != "active" or run.info.experiment_id != experiment_id
            or float(run.data.params["threshold"]) != threshold
            or receipt["oof_sha256"] != run.data.tags["oof_sha256"]
            or any(run.data.tags.get(k) != v for k, v in expected.items())):
        raise ValueError(f"Nested search provenance mismatch: {run.info.run_id}")


def verify_metrics(parent, receipt, frame, y, probabilities, folds, threshold):
    expected = {str(k) for k in np.unique(folds)}
    if (set(receipt["fold_run_ids"]) != expected or set(frame.fold) != expected | {""}
            or len(frame) != len(expected) + 1):
        raise ValueError("Missing or extra fold records")
    for row in frame.itertuples():
        if row.fold == "":
            run = parent
            mask = np.ones(len(y), dtype=bool)
            scope = "pooled"
        else:
            run = mlflow.get_run(receipt["fold_run_ids"][row.fold])
            if (run.data.tags.get("mlflow.parentRunId") != parent.info.run_id
                    or run.info.experiment_id != parent.info.experiment_id
                    or run.info.status != "FINISHED" or run.info.lifecycle_stage != "active"
                    or run.data.params["outer_fold"] != row.fold):
                raise ValueError(f"Invalid child run for fold {row.fold}")
            mask = folds == int(row.fold)
            scope = "fold"
        if row.scope != scope or row.run_id != run.info.run_id:
            raise ValueError("Wrong metric scope or run ID")
        target, p = y[mask], probabilities[mask]
        prediction = p >= threshold
        tn, fp, fn, tp = confusion_matrix(target, prediction, labels=[0, 1]).ravel()
        values = dict(n=len(p), tn=tn, fp=fp, fn=fn, tp=tp,
                      sensitivity=tp/(tp+fn), specificity=tn/(tn+fp),
                      brier_score=brier_score_loss(target, p),
                      roc_auc=roc_auc_score(target, p),
                      average_precision=average_precision_score(target, p),
                      f1=f1_score(target, prediction), mcc=matthews_corrcoef(target, prediction))
        for key, value in values.items():
            logged = [getattr(row, key), run.data.metrics[key]]
            if not np.allclose(logged, value, atol=1e-12, rtol=0):
                raise ValueError(f"{run.info.run_id}: inconsistent {key}")
