"""Replay the FS07 logistic baseline and explain its held-out log-odds."""

import warnings

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def explain(x, y, folds, expected, settings, tolerance):
    """Return (SHAP values, base log-odds, max OOF probability error).

    All rows must be aligned in the original development manifest order.
    Each fold uses its transformed training mean as the interventional reference.
    """
    x, y, folds, expected = map(np.asarray, (x, y, folds, expected))
    layout = settings["representations"]["FS07"]
    continuous = layout["continuous_columns"]
    descriptors = layout["descriptor_columns"]
    n_folds = settings["folds"]
    logistic = settings["logistic"]
    if x.ndim != 2 or x.shape[1] != 2060 or layout["columns"] != 2060:
        raise ValueError("Expected a 2060-column FS07 development matrix")
    n = x.shape[0]
    if any(vector.shape != (n,) for vector in (y, folds, expected)):
        raise ValueError("Labels, folds and expected probabilities must align with FS07 rows")
    if (not 0 <= descriptors <= x.shape[1] or len(continuous) != len(set(continuous))
            or any(col not in range(descriptors) for col in continuous)):
        raise ValueError("Invalid FS07 scaling column configuration")
    if x.dtype.kind not in "iuf" or not np.isfinite(x).all():
        raise ValueError("FS07 development features must be finite real numbers")
    bits = x[:, descriptors:]
    if np.any((bits != 0) & (bits != 1)):
        raise ValueError("FS07 fingerprint columns must be binary")
    if n_folds < 2 or set(folds) != set(range(n_folds)):
        raise ValueError("Fold IDs must match the configured baseline folds")
    if (expected.dtype.kind not in "iuf" or not np.isfinite(expected).all()
            or np.any((expected < 0) | (expected > 1))):
        raise ValueError("Expected OOF probabilities must be finite and in [0, 1]")
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("OOF probability tolerance must be finite and nonnegative")

    shap = np.empty(x.shape, dtype=np.float64)
    base = np.empty(n, dtype=np.float64)
    oof = np.empty(n, dtype=np.float64)
    with threadpool_limits(limits=1):
        for fold in range(n_folds):
            validation = folds == fold
            train_y = y[~validation]
            if set(train_y) != {0, 1} or set(y[validation]) != {0, 1}:
                raise ValueError(f"Both classes are required in training and validation for fold {fold}")

            # Match fit_baselines.predict_fold for the unweighted logistic model.
            train_x = x[~validation].astype(np.float64, copy=False)
            validation_x = x[validation].astype(np.float64, copy=False)
            if continuous:
                scaler = StandardScaler()
                train_x[:, continuous] = scaler.fit_transform(train_x[:, continuous])
                validation_x[:, continuous] = scaler.transform(validation_x[:, continuous])
            estimator = LogisticRegression(
                alpha=1 / logistic["C"],
                l1_ratio=0.0,
                class_weight=None,
                solver=logistic["solver"],
                tol=logistic["tolerance"],
                max_iter=logistic["max_iterations"],
            )
            with warnings.catch_warnings():
                warnings.simplefilter("error", ConvergenceWarning)
                estimator.fit(train_x, train_y)
            if np.any(estimator.n_iter_ >= logistic["max_iterations"]):
                raise RuntimeError(f"Logistic regression reached the iteration limit in fold {fold}")
            if estimator.classes_.tolist() != [0, 1]:
                raise ValueError("Estimator did not return the expected binary class order")

            mean = train_x.mean(axis=0)
            beta = estimator.coef_[0]
            values = (validation_x - mean) * beta
            offset = estimator.intercept_[0] + mean @ beta
            reconstructed = offset + values.sum(axis=1)
            logits = estimator.decision_function(validation_x)
            if (not np.isfinite(reconstructed).all() or not np.isfinite(logits).all()
                    or not np.allclose(reconstructed, logits, rtol=1e-12, atol=1e-12)):
                raise RuntimeError(f"Linear SHAP log-odds do not add up in fold {fold}")
            shap[validation] = values
            base[validation] = offset
            oof[validation] = estimator.predict_proba(validation_x)[:, 1]

    max_error = float(np.max(np.abs(oof - expected)))
    if not np.isfinite(max_error) or max_error > tolerance:
        raise RuntimeError(f"OOF probability error {max_error:.17g} exceeds tolerance {tolerance:.17g}")
    return shap, base, max_error
