"""Evaluate aligned five-class probabilities and paired model differences."""

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support

from expression_classification.data import CLASS_ORDER


def _validate_inputs(labels: pd.Series, probabilities: pd.DataFrame) -> np.ndarray:
    if not isinstance(labels, pd.Series) or not isinstance(probabilities, pd.DataFrame):
        raise ValueError("Labels must be a Series and probabilities a DataFrame")
    if labels.empty or labels.index.has_duplicates or probabilities.index.has_duplicates:
        raise ValueError("Sample IDs must be nonempty and unique")
    if labels.index.hasnans or probabilities.index.hasnans:
        raise ValueError("Sample IDs cannot be missing")
    if any(isinstance(sample_id, str) and not sample_id.strip() for sample_id in labels.index):
        raise ValueError("Sample IDs cannot be empty")
    if not labels.index.equals(probabilities.index):
        raise ValueError("Labels and probabilities must have identical sample ID order")
    if set(labels.unique()) - set(CLASS_ORDER) or labels.isna().any():
        raise ValueError("Labels contain missing or unexpected classes")
    if probabilities.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Probability columns must match CLASS_ORDER exactly")
    if any(not pd.api.types.is_numeric_dtype(dtype) for dtype in probabilities.dtypes):
        raise ValueError("Probabilities must be numeric")
    values = probabilities.to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("Probabilities must be finite")
    if (values < 0).any() or (values > 1).any():
        raise ValueError("Probabilities must lie within [0, 1]")
    if not np.allclose(values.sum(axis=1), 1, atol=1e-6, rtol=0):
        raise ValueError("Probability rows must sum to 1 within 1e-6")
    return values


def evaluate_model(labels: pd.Series, probabilities: pd.DataFrame) -> dict:
    """Score aligned predictions across the fixed five-class order."""
    values = _validate_inputs(labels, probabilities)
    predicted = np.asarray(CLASS_ORDER)[values.argmax(axis=1)]
    precision, recall, f1, support = precision_recall_fscore_support(
        labels, predicted, labels=CLASS_ORDER, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(labels, predicted)),
        "macro_f1": float(f1_score(labels, predicted, labels=CLASS_ORDER, average="macro", zero_division=0)),
        "per_class": {
            name: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, name in enumerate(CLASS_ORDER)
        },
        "confusion_matrix": pd.DataFrame(
            confusion_matrix(labels, predicted, labels=CLASS_ORDER),
            index=pd.Index(CLASS_ORDER, name="true"),
            columns=pd.Index(CLASS_ORDER, name="predicted"),
        ),
        "undefined_metrics": "zero_division=0",
    }


def paired_stratified_bootstrap(
    labels: pd.Series,
    mlp_probabilities: pd.DataFrame,
    logistic_probabilities: pd.DataFrame,
    *,
    n_resamples: int = 2000,
    seed: int = 42,
) -> dict:
    """Estimate a paired macro-F1 contrast conditional on fixed predictions."""
    mlp = _validate_inputs(labels, mlp_probabilities)
    logistic = _validate_inputs(labels, logistic_probabilities)
    if not isinstance(n_resamples, int) or n_resamples < 1:
        raise ValueError("n_resamples must be a positive integer")

    truth = labels.to_numpy()
    mlp_pred = np.asarray(CLASS_ORDER)[mlp.argmax(axis=1)]
    logistic_pred = np.asarray(CLASS_ORDER)[logistic.argmax(axis=1)]
    point = f1_score(truth, mlp_pred, labels=CLASS_ORDER, average="macro", zero_division=0)
    point -= f1_score(truth, logistic_pred, labels=CLASS_ORDER, average="macro", zero_division=0)
    groups = [np.flatnonzero(truth == name) for name in CLASS_ORDER]
    rng = np.random.default_rng(seed)
    differences = np.empty(n_resamples)
    for iteration in range(n_resamples):
        sampled = np.concatenate(
            [rng.choice(group, size=len(group), replace=True) for group in groups if len(group)]
        )
        differences[iteration] = (
            f1_score(truth[sampled], mlp_pred[sampled], labels=CLASS_ORDER, average="macro", zero_division=0)
            - f1_score(truth[sampled], logistic_pred[sampled], labels=CLASS_ORDER, average="macro", zero_division=0)
        )
    lower, upper = np.percentile(differences, [2.5, 97.5])
    return {
        "point_difference": float(point),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "n_resamples": n_resamples,
        "seed": seed,
        "method": "paired class-stratified percentile bootstrap; conditional on fixed models",
    }
