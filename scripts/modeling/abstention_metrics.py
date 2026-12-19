"""Joint similarity and confidence diagnostics for fixed binary predictions."""

from itertools import product

import numpy as np
import pandas as pd


def _unit_interval(values, name):
    values = np.asarray(values)
    if (values.ndim != 1 or not values.size or values.dtype.kind not in "biuf"
            or not ((0 <= values) & (values <= 1)).all()):
        raise ValueError(f"Expected {name} as a nonempty 1-D array of finite values in [0, 1]")
    return values.astype(float, copy=False)


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else np.nan


def evaluate(y, p, similarity, folds, similarity_grid, confidence_grid):
    """Evaluate every threshold pair on pooled rows and on each fold (0–4).

    The first four inputs are aligned by position. Labels are binary and
    probabilities, similarities, and grid values are in [0, 1]. Grid order
    is preserved, with similarity as the outer dimension. Acceptance requires
    both thresholds inclusively; probabilities at least 0.5 predict positive.

    Class coverage uses all rows of that true class within the scope.
    Confusion counts, sensitivity, and specificity use accepted rows only.
    Brier scores and error rates use the indicated accepted or rejected subset.
    A missing fold has zero counts, and zero denominators yield NaN.
    """
    y = np.asarray(y)
    if (y.ndim != 1 or not y.size or y.dtype.kind not in "biuf"
            or not ((y == 0) | (y == 1)).all()):
        raise ValueError("Expected y as a nonempty 1-D array of binary labels")
    p = _unit_interval(p, "p")
    similarity = _unit_interval(similarity, "similarity")
    similarity_grid = _unit_interval(similarity_grid, "similarity_grid")
    confidence_grid = _unit_interval(confidence_grid, "confidence_grid")
    folds = np.asarray(folds)
    if y.shape != p.shape or y.shape != similarity.shape or y.shape != folds.shape:
        raise ValueError("Expected y, p, similarity, and folds to have the same shape")
    if folds.dtype.kind not in "iu" or not ((0 <= folds) & (folds <= 4)).all():
        raise ValueError("Expected integer fold IDs from 0 to 4")

    confidence = np.maximum(p, 1 - p)
    positive = y == 1
    predicted_positive = p >= 0.5
    incorrect = predicted_positive != positive
    squared_error = (p - y) ** 2
    scopes = [("pooled", "all", np.ones(y.shape, dtype=bool))]
    scopes.extend(("fold", fold, folds == fold) for fold in range(5))

    rows = []
    for min_similarity, min_confidence in product(similarity_grid, confidence_grid):
        keep = (similarity >= min_similarity) & (confidence >= min_confidence)
        for scope, fold, in_scope in scopes:
            accepted = in_scope & keep
            rejected = in_scope & ~keep
            accepted_positive = accepted & positive
            accepted_negative = accepted & ~positive
            tp = np.count_nonzero(accepted_positive & predicted_positive)
            tn = np.count_nonzero(accepted_negative & ~predicted_positive)
            fp = np.count_nonzero(accepted_negative & predicted_positive)
            fn = np.count_nonzero(accepted_positive & ~predicted_positive)
            n_accepted = tp + tn + fp + fn
            rejected_positive = np.count_nonzero(rejected & positive)
            rejected_negative = np.count_nonzero(rejected & ~positive)
            n_rejected = rejected_positive + rejected_negative
            n_total = n_accepted + n_rejected
            rows.append(dict(
                min_similarity=min_similarity,
                min_confidence=min_confidence,
                scope=scope,
                fold=fold,
                n_total=n_total,
                n_accepted=n_accepted,
                coverage=_ratio(n_accepted, n_total),
                positive_coverage=_ratio(tp + fn, tp + fn + rejected_positive),
                negative_coverage=_ratio(tn + fp, tn + fp + rejected_negative),
                tp=tp,
                tn=tn,
                fp=fp,
                fn=fn,
                n_rejected=n_rejected,
                rejected_positive=rejected_positive,
                rejected_negative=rejected_negative,
                brier_accepted=_ratio(squared_error[accepted].sum(), n_accepted),
                brier_rejected=_ratio(squared_error[rejected].sum(), n_rejected),
                error_accepted=_ratio(fp + fn, n_accepted),
                error_rejected=_ratio(np.count_nonzero(rejected & incorrect), n_rejected),
                sensitivity=_ratio(tp, tp + fn),
                specificity=_ratio(tn, tn + fp),
            ))
    return pd.DataFrame(rows)
