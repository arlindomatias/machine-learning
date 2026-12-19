"""Fit one approved baseline and save out-of-fold development predictions."""

import csv
import json
import logging
import sys
import warnings
from hashlib import file_digest, sha256
from io import StringIO
from pathlib import Path

import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

SCRIPTS = Path(snakemake.scriptdir).parent
sys.path[:0] = [str(SCRIPTS / "mlops"), str(SCRIPTS / "acquisition")]
from baseline_tracking import baseline_run, fold_run, log_results
from phase2_io import rule_log, write_json, write_tsv


DEVELOPMENT_FIELDS = {"row_index", "structure_id", "y", "scaffold_fold", "random_fold"}
PREDICTION_FIELDS = ("structure_id", "fold", "y", "probability")
METRIC_NAMES = ("threshold", "n", "n_positive", "n_negative", "brier_score", "roc_auc",
                "average_precision", "mcc", "f1", "sensitivity", "specificity", "tn", "fp", "fn", "tp")
METRIC_FIELDS = ("design", "representation", "model", "scope", "fold", *METRIC_NAMES)
CLASS_WEIGHTS = {"logistic": None, "balanced": "balanced"}


def read_development(path, design, n_folds, expected_digest):
    content = Path(path).read_bytes()
    if sha256(content).hexdigest() != expected_digest:
        raise ValueError("Development manifest differs from the approved split")
    reader = csv.DictReader(StringIO(content.decode("utf-8"), newline=""), delimiter="\t", strict=True)
    header = reader.fieldnames or []
    if len(header) != len(DEVELOPMENT_FIELDS) or set(header) != DEVELOPMENT_FIELDS:
        raise ValueError("Expected the frozen development manifest schema")
    rows = list(reader)
    if any(None in row or None in row.values() or not row["structure_id"].strip() for row in rows):
        raise ValueError("Malformed development manifest row")
    rows.sort(key=lambda row: int(row["row_index"]))
    offsets = np.array([int(row["row_index"]) for row in rows], dtype=int)
    structure_ids = [row["structure_id"] for row in rows]
    if (len(set(structure_ids)) != len(rows) or len(set(offsets)) != len(rows)
            or np.any(offsets < 0) or {row["y"] for row in rows} != {"0", "1"}):
        raise ValueError("Development needs distinct structures and offsets and binary labels 0 and 1")
    y = np.array([int(row["y"]) for row in rows], dtype=int)
    folds = np.array([int(row[f"{design}_fold"]) for row in rows], dtype=int)
    if set(folds) != set(range(n_folds)):
        raise ValueError(f"{design} fold IDs must be exactly 0 through {n_folds - 1}")
    for fold in range(n_folds):
        validation = folds == fold
        if set(y[validation]) != {0, 1} or set(y[~validation]) != {0, 1}:
            raise ValueError(f"Both classes are required in training and validation for {design} fold {fold}")
    return structure_ids, offsets, y, folds


def read_features(matrix_path, receipt_path, representation, layout, offsets):
    with Path(receipt_path).open(encoding="utf-8") as stream:
        receipt = json.load(stream)
    with Path(matrix_path).open("rb") as stream:
        matrix_digest = file_digest(stream, "sha256").hexdigest()
    matrix_hashes = [item["sha256"] for item in receipt["inputs"] if item["kind"] == "matrix"]
    if receipt["representation"] != representation or matrix_hashes != [matrix_digest]:
        raise ValueError(f"{representation} matrix does not match its phase 3 feature receipt")
    matrix = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    if (matrix.ndim != 2 or matrix.shape[1] != layout["columns"]
            or offsets[-1] >= matrix.shape[0] or matrix.dtype.kind not in "iuf"):
        raise ValueError(f"{representation} dimensions, offsets or numeric dtype are invalid")
    descriptors = layout["descriptor_columns"]
    continuous = layout["continuous_columns"]
    if (not 0 <= descriptors <= matrix.shape[1] or len(continuous) != len(set(continuous))
            or any(col not in range(descriptors) for col in continuous)):
        raise ValueError(f"{representation} has invalid scaling column configuration")
    features = matrix[offsets]
    if not np.isfinite(features).all():
        raise ValueError(f"{representation} has nonfinite development features")
    bits = features[:, descriptors:]
    if np.any((bits != 0) & (bits != 1)):
        raise ValueError(f"{representation} fingerprint columns are not binary")
    return features


def predict_fold(model, features, y, validation, continuous, logistic):
    train_y = y[~validation]
    if model == "prior":
        estimator = DummyClassifier(strategy="prior")
        train_x = np.zeros((len(train_y), 1))
        validation_x = np.zeros((np.count_nonzero(validation), 1))
    else:
        train_x = features[~validation].astype(np.float64, copy=False)
        validation_x = features[validation].astype(np.float64, copy=False)
        if continuous:
            scaler = StandardScaler()
            train_x[:, continuous] = scaler.fit_transform(train_x[:, continuous])
            validation_x[:, continuous] = scaler.transform(validation_x[:, continuous])
        estimator = LogisticRegression(
            # In scikit-learn 1.10, alpha = 1 / C replaces the deprecated C argument.
            alpha=1 / logistic["C"],
            l1_ratio=0.0,
            class_weight=CLASS_WEIGHTS[model],
            solver=logistic["solver"],
            tol=logistic["tolerance"],
            max_iter=logistic["max_iterations"],
        )
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        estimator.fit(train_x, train_y)
    if model != "prior" and np.any(estimator.n_iter_ >= logistic["max_iterations"]):
        raise RuntimeError("Logistic regression reached the configured iteration limit")
    if estimator.classes_.tolist() != [0, 1]:
        raise ValueError("Estimator did not return the expected binary class order")
    return estimator.predict_proba(validation_x)[:, 1]


def scores(y, probability, threshold):
    if not np.isfinite(probability).all() or np.any((probability < 0) | (probability > 1)):
        raise ValueError("Missing or invalid out-of-fold probabilities")
    prediction = probability >= threshold
    tn, fp, fn, tp = (int(value) for value in confusion_matrix(y, prediction, labels=[0, 1]).ravel())
    return {
        "threshold": threshold,
        "n": len(y),
        "n_positive": tp + fn,
        "n_negative": tn + fp,
        "brier_score": float(brier_score_loss(y, probability, pos_label=1)),
        "roc_auc": float(roc_auc_score(y, probability)),
        "average_precision": float(average_precision_score(y, probability, pos_label=1)),
        "mcc": float(matthews_corrcoef(y, prediction)),
        "f1": float(f1_score(y, prediction, pos_label=1, zero_division=0)),
        "sensitivity": tp / (tp + fn),
        "specificity": tn / (tn + fp),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
    }


def run(workflow):
    design = workflow.params.design
    representation = workflow.params.representation
    model = workflow.params.model
    settings = workflow.params.settings
    if design not in {"scaffold", "random"} or model not in {"prior", *CLASS_WEIGHTS}:
        raise ValueError(f"Unsupported baseline design/model: {design}/{model}")
    n_folds = settings["folds"]
    threshold = settings["threshold"]
    layout = settings["representations"][representation]
    logistic = settings["logistic"]
    continuous = layout["continuous_columns"]
    dimensions = dict(design=design, representation=representation, model=model)
    inputs = dict(matrix=str(workflow.input.matrix), development=str(workflow.input.development))
    inputs.update({f"provenance_{index:02d}": str(path)
                   for index, path in enumerate(workflow.input.provenance, start=1)})
    receipt_path = str(workflow.input.feature_receipt)
    structure_ids, offsets, y, folds = read_development(
        inputs["development"], design, n_folds, settings["frozen_development_sha256"],
    )
    features = read_features(inputs["matrix"], receipt_path, representation, layout, offsets)
    params = {
        **dimensions,
        "n_folds": n_folds,
        "threshold": threshold,
        "positive_label": 1,
        "feature_columns": features.shape[1],
        "sklearn_version": sklearn.__version__,
        "numpy_version": np.__version__,
    }
    if model == "prior":
        params["strategy"] = "prior"
    else:
        params.update(
            C=logistic["C"], alpha=1 / logistic["C"], penalty="l2",
            class_weight=CLASS_WEIGHTS[model], solver=logistic["solver"],
            tolerance=logistic["tolerance"], max_iterations=logistic["max_iterations"],
            fit_intercept=True, scale_columns=",".join(map(str, continuous)),
        )

    run_name = f"{design}-{representation}-{model}"
    oof = np.full(len(y), np.nan)
    aggregate = []
    fold_run_ids = {}
    with (
        threadpool_limits(limits=1, user_api="blas"),
        baseline_run(workflow.params.tracking_uri, workflow.params.experiment, run_name,
                     params, inputs, receipt_path) as parent_run_id,
    ):
        for fold in range(n_folds):
            validation = folds == fold
            with fold_run(fold) as child_run_id:
                oof[validation] = predict_fold(model, features, y, validation, continuous, logistic)
                metrics = scores(y[validation], oof[validation], threshold)
                log_results(metrics)
            fold_run_ids[str(fold)] = child_run_id
            aggregate.append(dict(**dimensions, scope="fold", fold=fold, **metrics))
        pooled = scores(y, oof, threshold)
        log_results(pooled)
        aggregate.append(dict(**dimensions, scope="pooled", fold="", **pooled))

    write_tsv(workflow.output.metrics, METRIC_FIELDS, aggregate)
    write_tsv(workflow.output.predictions, PREDICTION_FIELDS, (
        dict(structure_id=structure_id, fold=int(fold), y=int(label), probability=float(probability))
        for structure_id, fold, label, probability in zip(structure_ids, folds, y, oof, strict=True)
    ))
    write_json(workflow.output.receipt, {
        "schema_version": 1,
        **dimensions,
        "parent_run_id": parent_run_id,
        "fold_run_ids": fold_run_ids,
    })
    logging.info("Completed %s on %d development structures across %d folds", run_name, len(y), n_folds)


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
