"""Validation-fold interpretation of grouped forests and binary RBF SVMs."""

from operator import index

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from sklearn.utils.validation import check_array, check_is_fitted


def _base_model(fitted):
    check_is_fitted(fitted, ["estimator_", "classes_"])
    pipeline = fitted.estimator_
    calibrator = None
    if isinstance(pipeline, CalibratedClassifierCV):
        if (pipeline.method != "sigmoid" or pipeline.ensemble is not False
                or len(pipeline.calibrated_classifiers_) != 1):
            raise ValueError("Expected sigmoid calibration with ensemble=False")
        calibrated, = pipeline.calibrated_classifiers_
        calibrator, = calibrated.calibrators
        pipeline = calibrated.estimator
    if (not isinstance(pipeline, Pipeline)
            or pipeline.steps[:-1] != [("scale", "passthrough")]
            or pipeline.steps[-1][0] != "model"):
        raise ValueError("Expected a model pipeline with passthrough preprocessing")
    model = pipeline.named_steps["model"]
    if not all(np.array_equal(estimator.classes_, [0, 1]) for estimator in (fitted, model)):
        raise ValueError("Expected classes [0, 1], with class 1 in the second column")
    return model, calibrator


def _check_error(observed, expected, tolerance, description):
    error = float(np.max(np.abs(observed - expected)))
    if not np.isfinite(error) or error > tolerance:
        raise ValueError(f"{description}: maximum absolute error {error:.6g} exceeds {tolerance:.6g}")
    return error


def tree_shap(fitted, x):
    """Return (rows × 167 TreeSHAP values for pre-calibration P(1), max error)."""
    import shap

    forest, _ = _base_model(fitted)
    x = check_array(x, dtype="numeric")
    if not isinstance(forest, (RandomForestClassifier, ExtraTreesClassifier)):
        raise ValueError("Expected a random forest or extra-trees classifier")
    if x.shape[1] != 167 or forest.n_features_in_ != 167:
        raise ValueError("Expected 167 FS04 features in both model and validation data")

    # TreeExplainer's "raw" output for these forests is the mean leaf probability.
    explainer = shap.TreeExplainer(
        forest, feature_perturbation="tree_path_dependent", model_output="raw",
    )
    values = explainer.shap_values(x, check_additivity=False)
    if values.shape != (*x.shape, 2):
        raise ValueError(f"Unexpected forest TreeSHAP shape: {values.shape}")
    positive_values = values[:, :, 1]
    reconstructed = explainer.expected_value[1] + positive_values.sum(axis=1)
    error = _check_error(reconstructed, forest.predict_proba(x)[:, 1], 1e-7, "TreeSHAP additivity")
    return positive_values, error


def _rbf_scores(svm, x):
    """Compute original and single-bit toggle decision scores for each row."""
    support = svm.support_vectors_
    if not np.all((support == 0) | (support == 1)):
        raise ValueError("Expected binary FS05 support vectors")

    distance = x.sum(axis=1)[:, None] + support.sum(axis=1) - 2 * (x @ support.T)
    gamma = svm._gamma  # SVC's resolved gamma, including gamma="scale".
    coefficients = svm.dual_coef_[0]  # Public binary decision_function sign.
    weighted_kernel = np.exp(-gamma * distance) * coefficients
    original = weighted_kernel.sum(axis=1) + svm.intercept_[0]

    # A toggle adds one to the distance for matching support bits and subtracts
    # one for mismatches. Start with +1 everywhere and correct the mismatches.
    farther = weighted_kernel * np.exp(-gamma)
    correction = np.exp(-gamma * np.maximum(distance - 1, 0)) * coefficients - farther
    correction[distance == 0] = 0  # Identical rows have no mismatching bits.
    support_ones = correction @ support
    mismatch = np.where(x == 0, support_ones, correction.sum(axis=1)[:, None] - support_ones)
    toggled = farther.sum(axis=1)[:, None] + mismatch + svm.intercept_[0]
    return original, toggled


def _verify_toggles(fitted, svm, x, scores, probabilities):
    # Cover the fold and fingerprint positions without drawing from the shuffle RNG.
    sample_rows = np.linspace(0, len(x) - 1, min(len(x), 4), dtype=int)
    sample_bits = np.linspace(0, x.shape[1] - 1, 5, dtype=int)
    rows = np.repeat(sample_rows, len(sample_bits))
    bits = np.tile(sample_bits, len(sample_rows))
    # Also check both toggle directions whenever both bit values occur.
    extra_rows, extra_bits = np.unravel_index([x.argmin(), x.argmax()], x.shape)
    rows = np.concatenate((rows, extra_rows))
    bits = np.concatenate((bits, extra_bits))
    toggled = x[rows]
    toggled[np.arange(len(rows)), bits] = 1 - x[rows, bits]
    _check_error(scores[rows, bits], svm.decision_function(toggled), 1e-8, "SVM toggle scores")
    _check_error(probabilities[rows, bits], fitted.predict_proba(toggled)[:, 1],
                 1e-8, "SVM toggle probabilities")


def svm_importance(fitted, x, y, repeats, seed):
    """Return validation Brier increases with shape (repeats, 2048).

    Use one NumPy default_rng(seed) (PCG64) per call. In ascending repeat
    order, draw rng.permutation(n_rows) for each bit in ascending column
    order, including constant bits. The result indexes the donor row for
    each validation row in that column. Verification consumes no RNG draws.
    """
    svm, calibrator = _base_model(fitted)
    if (not isinstance(svm, SVC) or svm.kernel != "rbf"
            or hasattr(svm, "predict_proba") or calibrator is None):
        raise ValueError("Expected an RBF SVC with grouped sigmoid calibration")
    x = check_array(x, dtype=np.float64)
    if x.shape[1] != 2048 or svm.n_features_in_ != 2048 or not np.all((x == 0) | (x == 1)):
        raise ValueError("Expected 2048 binary FS05 features in model and validation data")
    y = np.asarray(y)
    if y.shape != (len(x),) or not np.isin(y, [0, 1]).all():
        raise ValueError("Expected one binary label per validation row")
    y = y.astype(float, copy=False)
    repeats = index(repeats)
    importance = np.empty((repeats, x.shape[1]))
    rng = np.random.default_rng(index(seed))

    original, toggled = _rbf_scores(svm, x)
    probabilities = calibrator.predict(toggled.ravel()).reshape(toggled.shape)
    direct = fitted.predict_proba(x)[:, 1]
    _check_error(original, svm.decision_function(x), 1e-8, "SVM original scores")
    _check_error(calibrator.predict(original), direct, 1e-8, "SVM original probabilities")
    _verify_toggles(fitted, svm, x, toggled, probabilities)

    # Permutations only affect rows whose donated bit differs from their own.
    brier_change = (probabilities - y[:, None]) ** 2 - ((direct - y) ** 2)[:, None]
    changes_by_bit = np.ascontiguousarray(brier_change.T)
    bits_by_column = np.ascontiguousarray(x.T, dtype=bool)
    for repeat in range(repeats):
        for bit, (bit_values, changes) in enumerate(zip(bits_by_column, changes_by_bit)):
            changed = bit_values != bit_values[rng.permutation(len(x))]
            importance[repeat, bit] = changes[changed].sum() / len(x)
    return importance
