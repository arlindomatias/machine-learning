"""Fit the final FS05 probability model from strict development rows."""

import warnings

import numpy as np
from sklearn import config_context
from sklearn.exceptions import ConvergenceWarning
from sklearn.model_selection import RandomizedSearchCV
from sklearn.utils.validation import check_X_y
from threadpoolctl import threadpool_limits

if __package__:
    from .nested_models import _counts, _GroupedClassifier, _grouped_folds, _pipeline
else:
    from nested_models import _counts, _GroupedClassifier, _grouped_folds, _pipeline


def _fold_counts(y, groups, splits):
    return [
        dict(fold=fold, train=_counts(y[train], groups[train]),
             validation=_counts(y[validation], groups[validation]))
        for fold, (train, validation) in enumerate(splits)
    ]


def fit_final(x, y, groups, settings):
    """Return the fitted sklearn calibrator and aggregate search diagnostics.

    The caller supplies only strict development rows in manifest order, with
    their integer scaffold component IDs. For class calls, use the positive
    probability from predict_proba and apply p >= threshold without abstaining.
    """
    x, y = check_X_y(x, y, dtype="numeric")
    groups = np.asarray(groups)
    if not np.array_equal(np.unique(y), [0, 1]):
        raise ValueError("Development labels must contain both 0 and 1")
    if groups.shape != y.shape or groups.dtype.kind not in "iu":
        raise ValueError("Development requires one integer scaffold component ID per row")
    y = y.astype(int, copy=False)

    layout = settings["layouts"]["FS05"]
    if x.shape[1] != layout["columns"]:
        raise ValueError("Wrong feature width for FS05")
    seed = settings["seed"]
    calibration_folds = settings["calibration_folds"]
    iterations = settings["search_iterations"]
    grid = settings["search_space"]["svm"]
    if grid.keys() != {"C", "gamma"}:
        raise ValueError("The final SVM search space must contain only C and gamma")
    if len(set(grid["C"])) * len(set(grid["gamma"])) < iterations:
        raise ValueError("The final SVM search space has too few distinct candidates")
    if any(len(values) != len(set(values)) for values in grid.values()):
        raise ValueError("The final SVM search space must not contain duplicate values")

    inner = _grouped_folds(y, groups, settings["inner_folds"], seed, "Final SVM search")
    # Check and summarize the same calibration splits that the estimator will
    # regenerate within each search fit and again in the full development refit.
    inner_counts = _fold_counts(y, groups, inner)
    for fold, (train, _) in enumerate(inner):
        labels, components = y[train], groups[train]
        calibration = _grouped_folds(
            labels, components, calibration_folds, seed, f"Search fold {fold} calibration",
        )
        inner_counts[fold]["calibration_folds"] = _fold_counts(labels, components, calibration)
    final_calibration = _grouped_folds(y, groups, calibration_folds, seed, "Final SVM calibration")

    pipeline = _pipeline("svm", layout["continuous_columns"], settings, seed)
    estimator = _GroupedClassifier(pipeline, "sigmoid", calibration_folds, seed)
    scoring = "neg_brier_score"
    search = RandomizedSearchCV(
        estimator, {f"pipeline__model__{key}": values for key, values in grid.items()},
        n_iter=iterations, scoring=scoring, cv=inner, random_state=seed,
        n_jobs=1, error_score="raise", refit=True,
    )
    # SearchCV slices the calibration groups to the training rows of each fold.
    with config_context(enable_metadata_routing=False), threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        search.fit(x, y, calibration_groups=groups)

    results = search.cv_results_
    trials = [
        dict(
            params={key.removeprefix("pipeline__model__"): value for key, value in parameters.items()},
            fold_brier=[-float(results[f"split{fold}_test_score"][trial]) for fold in range(len(inner))],
            inner_brier=-float(results["mean_test_score"][trial]),
            rank=int(results["rank_test_score"][trial]),
        )
        for trial, parameters in enumerate(results["params"])
    ]
    selected = trials[search.best_index_]
    details = dict(
        selected_params=selected["params"], calibration="sigmoid", seed=seed,
        scoring=scoring, threshold=0.5, abstention=False,
        inner_brier=selected["inner_brier"], trials=trials,
        counts={
            "development": _counts(y, groups),
            "inner_folds": inner_counts,
            "final_calibration_folds": _fold_counts(y, groups, final_calibration),
        },
    )
    return search.best_estimator_.estimator_, details
