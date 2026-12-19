"""Calibration diagnostics for fixed binary probabilities."""

import math
from operator import index

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit


def _residual(direction, linear_predictor):
    # d(binary negative log likelihood)/d(linear predictor), without
    # subtracting a probability rounded to one from a positive label.
    return direction * np.exp(-np.logaddexp(0.0, -direction * linear_predictor))


def _offset_intercept(direction, offset, prevalence_logit):
    # At either end all fitted logits lie on one side of the prevalence logit.
    lower = prevalence_logit - float(np.max(offset)) - 1.0
    upper = prevalence_logit - float(np.min(offset)) + 1.0
    return brentq(lambda intercept: _residual(direction, offset + intercept).sum(), lower, upper)


def _joint_calibration(y, logits, direction, prevalence_logit):
    minimum, maximum = float(logits.min()), float(logits.max())
    if minimum == maximum:
        return math.nan, math.nan, "constant_logit"
    negative, positive = logits[y == 0], logits[y == 1]
    gap = max(positive.min() - negative.max(), negative.min() - positive.max())
    if gap >= 0:
        status = "complete_separation" if gap > 0 else "quasi_separation"
        return math.nan, math.nan, status

    center = (minimum + maximum) / 2
    scale = (maximum - minimum) / 2
    standardized = (logits - center) / scale

    def slope_score(slope):
        offset = slope * standardized
        intercept = _offset_intercept(direction, offset, prevalence_logit)
        return float(standardized @ _residual(direction, offset + intercept))

    try:
        at_zero = slope_score(0.0)
        slope = 0.0
        if at_zero != 0:
            endpoint = math.copysign(1.0, -at_zero)
            for _ in range(32):
                score = slope_score(endpoint)
                if score == 0 or (score > 0) != (at_zero > 0):
                    slope = brentq(slope_score, min(0.0, endpoint), max(0.0, endpoint))
                    break
                endpoint *= 2
            else:
                return math.nan, math.nan, "numerical_failure"
        offset = slope * standardized
        intercept = _offset_intercept(direction, offset, prevalence_logit)
        fitted_logits = intercept + offset
        information = expit(fitted_logits) * expit(-fitted_logits)
        if information.sum() == 0:
            return math.nan, math.nan, "numerical_failure"
        centered = standardized - np.average(standardized, weights=information)
        if np.average(centered**2, weights=information) <= np.finfo(float).eps:
            return math.nan, math.nan, "numerical_failure"
        slope /= scale
        intercept -= slope * center
        if math.isfinite(intercept) and math.isfinite(slope):
            return intercept, slope, "ok"
    except (RuntimeError, ValueError):
        pass
    return math.nan, math.nan, "numerical_failure"


def diagnose(y, p, n_bins, epsilon):
    """Return a binary calibration summary and equal-width reliability bins.

    ``y`` and ``p`` are aligned nonempty 1-D arrays with labels 0/1 and
    probabilities in [0, 1]. Bin IDs are zero-based; boundary values go in the
    bin to their right, except 1, which belongs to the last bin. Empty bin
    means are NaN. ECE weights each bin's absolute calibration gap by its
    sample fraction.

    Only natural-log loss and logit-based fits use epsilon clipping. The
    joint fit estimates intercept and slope of the original clipped logit;
    calibration-in-the-large estimates an intercept with that logit as an
    offset (slope fixed at 1). Undefined fits return NaN and a status.

    Murphy's components use bin-mean probabilities. The residual is raw
    Brier minus binned Brier; both decomposition identities are checked.
    """
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    if y.ndim != 1 or y.shape != p.shape or not len(y):
        raise ValueError("Labels and probabilities must be aligned, nonempty one-dimensional arrays")
    if not np.isin(y, [0, 1]).all() or not (np.isfinite(p).all() and ((0 <= p) & (p <= 1)).all()):
        raise ValueError("Expected labels in {0, 1} and finite probabilities in [0, 1]")
    n_bins = index(n_bins)
    epsilon = float(epsilon)
    if n_bins < 1 or not 0 < epsilon < 0.5:
        raise ValueError("Expected a positive bin count and epsilon strictly between 0 and 0.5")

    edges = np.arange(n_bins + 1, dtype=float) / n_bins
    assignments = np.searchsorted(edges[1:-1], p, side="right")
    counts = np.bincount(assignments, minlength=n_bins)
    used = counts > 0
    mean_p = np.full(n_bins, np.nan)
    observed = np.full(n_bins, np.nan)
    mean_p[used] = np.bincount(assignments, weights=p, minlength=n_bins)[used] / counts[used]
    observed[used] = np.bincount(assignments, weights=y, minlength=n_bins)[used] / counts[used]
    bins = [
        dict(bin=i, lower=float(edges[i]), upper=float(edges[i + 1]), n=int(counts[i]),
             mean_probability=float(mean_p[i]), observed_rate=float(observed[i]))
        for i in range(n_bins)
    ]

    n_positive = int(y.sum())
    prevalence = n_positive / len(y)
    weights = counts[used] / len(y)
    gaps = mean_p[used] - observed[used]
    reliability = float(weights @ (gaps**2))
    resolution = float(weights @ ((observed[used] - prevalence)**2))
    uncertainty = prevalence * (1 - prevalence)
    brier = float(np.mean((p - y)**2))
    binned_brier = float(np.mean((mean_p[assignments] - y)**2))
    residual = brier - binned_brier
    decomposed = reliability - resolution + uncertainty
    if not (math.isclose(binned_brier, decomposed, abs_tol=1e-12, rel_tol=1e-12)
            and math.isclose(brier, decomposed + residual, abs_tol=1e-12, rel_tol=1e-12)):
        raise ArithmeticError("Brier decomposition does not reconstruct the scores")

    # Work in log space so the upper endpoint uses exactly log(epsilon),
    # including when 1 - epsilon rounds to 1.
    low = p < epsilon
    high = (p > 1 - epsilon) | (p == 1)
    log_p = np.log(np.maximum(p, epsilon))
    log_p[high] = math.log1p(-epsilon)
    log_not_p = np.empty_like(p)
    log_not_p[high] = math.log(epsilon)
    log_not_p[~high] = np.log1p(-np.maximum(p[~high], epsilon))
    logits = log_p - log_not_p
    log_loss = -float(np.mean(np.where(y == 1, log_p, log_not_p)))

    intercept = slope = offset = math.nan
    joint_status = offset_status = "single_class"
    if 0 < n_positive < len(y):
        direction = 1 - 2 * y
        prevalence_logit = math.log(n_positive) - math.log(len(y) - n_positive)
        intercept, slope, joint_status = _joint_calibration(y, logits, direction, prevalence_logit)
        try:
            offset = _offset_intercept(direction, logits, prevalence_logit)
            offset_status = "ok"
        except (RuntimeError, ValueError):
            offset_status = "numerical_failure"

    summary = dict(
        n=len(y), n_positive=n_positive, prevalence=prevalence, n_bins=n_bins, epsilon=epsilon,
        n_clipped=int(np.count_nonzero(low | high)),
        n_wrong_extremes=int(np.count_nonzero(((p == 0) & (y == 1)) | ((p == 1) & (y == 0)))),
        log_loss=log_loss, ece=float(weights @ np.abs(gaps)),
        calibration_intercept=intercept, calibration_slope=slope, calibration_fit_status=joint_status,
        calibration_in_the_large=offset, calibration_in_the_large_status=offset_status,
        brier_score=brier, brier_binned=binned_brier, brier_reliability=reliability,
        brier_resolution=resolution, brier_uncertainty=uncertainty, brier_binning_residual=residual,
    )
    return summary, bins
