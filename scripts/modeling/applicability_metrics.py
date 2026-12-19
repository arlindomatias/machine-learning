"""Descriptive applicability diagnostics for fixed development predictions."""

import numpy as np
import pandas as pd


def _validate_folds(folds, n_rows):
    folds = np.asarray(folds)
    if folds.shape != (n_rows,) or folds.dtype.kind not in "iu" or (folds < 0).any():
        raise ValueError("Expected aligned, nonnegative integer fold IDs")
    return folds


def _unit_interval(values, name):
    values = np.asarray(values)
    if (values.ndim != 1 or not values.size or values.dtype.kind not in "biuf"
            or not ((0 <= values) & (values <= 1)).all()):
        raise ValueError(f"Expected {name} as a nonempty 1-D array of finite values in [0, 1]")
    return values.astype(float, copy=False)


def nearest_similarity(x, folds):
    """Return the maximum bit Tanimoto to another fold, in the original row order.

    Rows of ``x`` are aligned with nonnegative integer fold IDs. At least two
    folds must be present. Two empty bit vectors have similarity zero.
    """
    if (not isinstance(x, np.ndarray) or x.ndim != 2 or not all(x.shape)
            or x.dtype.kind not in "biuf" or not ((x == 0) | (x == 1)).all()):
        raise ValueError("Expected x as a nonempty 2-D binary ndarray")
    folds = _validate_folds(folds, len(x))
    unique_folds = np.unique(folds)
    if len(unique_folds) < 2:
        raise ValueError("Nearest similarity requires at least two folds")

    # Floating-point BLAS counts these binary intersections exactly, without
    # the overflow of uint8 dot products. Batch queries to bound pairwise memory.
    bits = np.asarray(x, dtype=np.float64, order="C")
    bit_counts = bits.sum(axis=1)
    nearest = np.empty(len(x), dtype=float)
    for fold in unique_folds:
        query_rows = np.flatnonzero(folds == fold)
        reference_bits = bits[folds != fold]
        reference_counts = bit_counts[folds != fold]
        for start in range(0, len(query_rows), 256):
            rows = query_rows[start:start + 256]
            intersection = bits[rows] @ reference_bits.T
            union = bit_counts[rows, None] + reference_counts - intersection
            np.divide(intersection, union, out=intersection, where=union != 0)
            nearest[rows] = intersection.max(axis=1)
    return nearest


def summarize(y, p, similarity, folds, cutoffs):
    """Return pooled metrics by axis and cutoff, preserving cutoff order.

    Inputs describe the same development rows. Each cutoff is applied
    inclusively to both similarity and confidence. Classification uses
    p >= 0.5, and rates without observations in their denominator are NaN.
    """
    y = np.asarray(y)
    if (y.ndim != 1 or not y.size or y.dtype.kind not in "biuf"
            or not ((y == 0) | (y == 1)).all()):
        raise ValueError("Expected y as a nonempty 1-D array of binary labels")
    p = _unit_interval(p, "probabilities")
    similarity = _unit_interval(similarity, "similarities")
    cutoffs = _unit_interval(cutoffs, "cutoffs")
    folds = _validate_folds(folds, len(y))
    if y.shape != p.shape or y.shape != similarity.shape:
        raise ValueError("Expected aligned labels, probabilities and similarities")

    confidence = np.maximum(p, 1 - p)
    positive = y == 1
    correct = (p >= 0.5) == positive
    squared_error = (p - y) ** 2
    rows = []
    for axis, score in (("similarity", similarity), ("confidence", confidence)):
        for minimum in cutoffs:
            keep = score >= minimum
            keep_positive = keep & positive
            keep_negative = keep & ~positive
            n = np.count_nonzero(keep)
            n_positive = np.count_nonzero(keep_positive)
            n_negative = n - n_positive
            rows.append(dict(
                axis=axis,
                minimum=float(minimum),
                n=n,
                coverage=n / len(y),
                n_positive=n_positive,
                n_negative=n_negative,
                brier_score=squared_error[keep].mean() if n else np.nan,
                error_rate=(~correct[keep]).mean() if n else np.nan,
                specificity=correct[keep_negative].mean() if n_negative else np.nan,
                sensitivity=correct[keep_positive].mean() if n_positive else np.nan,
                n_folds=len(np.unique(folds[keep])),
            ))
    return pd.DataFrame(rows)
