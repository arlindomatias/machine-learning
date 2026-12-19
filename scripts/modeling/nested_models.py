"""Grouped hyperparameter and calibration search on one outer training split."""

import math
import warnings

import numpy as np
from sklearn import config_context
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.model_selection import ParameterSampler, RandomizedSearchCV, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.utils.validation import check_is_fitted, check_X_y
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier


def _grouped_folds(y, groups, n_splits, seed, scope):
    if any(len(np.unique(groups[y == label])) < n_splits for label in (0, 1)):
        raise ValueError(f"{scope}: need at least {n_splits} groups bearing each class")
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    splits = list(splitter.split(np.zeros(len(y)), y, groups))
    for fold, (train, validation) in enumerate(splits):
        if np.intersect1d(groups[train], groups[validation]).size:
            raise ValueError(f"{scope} fold {fold}: a group crosses the training/validation boundary")
        if set(y[train]) != {0, 1} or set(y[validation]) != {0, 1}:
            raise ValueError(f"{scope} fold {fold}: both classes are required on each side")
    covered = np.bincount(np.concatenate([validation for _, validation in splits]), minlength=len(y))
    if not np.all(covered == 1):
        raise ValueError(f"{scope}: validation folds must partition the training rows")
    return splits


class _GroupedClassifier(ClassifierMixin, BaseEstimator):
    """Fit a pipeline, optionally calibrating it from group-disjoint OOF scores."""

    def __init__(self, pipeline, calibration, calibration_folds, seed):
        self.pipeline = pipeline
        self.calibration = calibration
        self.calibration_folds = calibration_folds
        self.seed = seed

    def fit(self, X, y, calibration_groups=None):
        if calibration_groups is None or len(calibration_groups) != len(y):
            raise ValueError("Calibration group IDs must align with the current training split")
        estimator = clone(self.pipeline)
        if self.calibration != "uncalibrated":
            cv = _grouped_folds(y, calibration_groups, self.calibration_folds, self.seed, "Calibration")
            # Each prediction used to fit the calibrator comes from a pipeline
            # fitted without that row's group, including its preprocessing.
            estimator = CalibratedClassifierCV(
                estimator, method=self.calibration, cv=cv, ensemble=False, n_jobs=1,
            )
        self.estimator_ = estimator.fit(X, y)
        self.classes_ = self.estimator_.classes_
        return self

    def predict_proba(self, X):
        check_is_fitted(self)
        return self.estimator_.predict_proba(X)

    def predict(self, X):
        check_is_fitted(self)
        return self.estimator_.predict(X)


def _pipeline(model, continuous, settings, seed):
    tree_params = dict(n_estimators=settings["trees"], random_state=seed, n_jobs=1)
    if model == "rf":
        estimator = RandomForestClassifier(**tree_params)
    elif model == "extra":
        estimator = ExtraTreesClassifier(**tree_params)
    elif model == "xgb":
        estimator = XGBClassifier(
            **tree_params, device="cpu", tree_method="hist", objective="binary:logistic",
        )
    elif model == "svm":
        # SVC's default disables libsvm probabilities. Only the grouped
        # calibrator may convert its decision scores into probabilities.
        estimator = SVC(
            kernel="rbf", random_state=seed, max_iter=settings["svm_max_iterations"], cache_size=128,
        )
    else:
        raise ValueError(f"Unknown classifier: {model}")
    transform = "passthrough"
    if continuous:
        transform = ColumnTransformer(
            [("continuous", StandardScaler(), continuous)], remainder="passthrough", n_jobs=1,
        )
    return Pipeline([("scale", transform), ("model", estimator)])


def _calibration_options(model, y, groups, inner, settings, seed):
    methods = ["uncalibrated"] if model != "svm" else []
    excluded = {} if methods else {"uncalibrated": "SVM decision scores are not probabilities"}
    training_sets = [("Outer training", y, groups)]
    training_sets.extend((f"Inner fold {fold} training", y[train], groups[train])
                         for fold, (train, _) in enumerate(inner))
    for scope, labels, cluster_ids in training_sets:
        try:
            _grouped_folds(labels, cluster_ids, settings["calibration_folds"], seed, scope)
        except ValueError as error:
            excluded.update(sigmoid=str(error), isotonic=str(error))
            break
    else:
        methods.append("sigmoid")
        min_rows = settings["isotonic_min_rows"]
        min_class_rows = settings["isotonic_min_class_rows"]
        # With ensemble=False, each calibrator sees one pooled OOF score per
        # training row, so check support on every pool, including final refit.
        for scope, labels, _ in training_sets:
            if len(labels) < min_rows or np.bincount(labels, minlength=2).min() < min_class_rows:
                excluded["isotonic"] = (
                    f"{scope}: requires at least {min_rows} pooled OOF rows "
                    f"and {min_class_rows} rows per class"
                )
                break
        else:
            methods.append("isotonic")
    if not methods:
        raise ValueError(f"No supported probability estimator for {model}: {excluded['sigmoid']}")
    return methods, excluded


def _counts(y, groups):
    return dict(n_rows=len(y), n_groups=int(np.unique(groups).size),
                n_negative=int(np.count_nonzero(y == 0)), n_positive=int(np.count_nonzero(y == 1)))


def fit_outer(X, y, groups, model, representation, settings, seed):
    """Return a fitted probability estimator and aggregate search details.

    X, y and integer scaffold components must contain only one outer training
    partition. The caller can then pass raw outer validation features directly
    to predict_proba; every candidate fits its preprocessing on training data.
    """
    X, y = check_X_y(X, y, dtype="numeric")
    groups = np.asarray(groups)
    if not np.array_equal(np.unique(y), [0, 1]):
        raise ValueError("Outer training labels must contain both 0 and 1")
    if groups.shape != y.shape or groups.dtype.kind not in "iu":
        raise ValueError("Outer training requires one integer scaffold component ID per row")
    if model not in settings["models"] or representation not in settings["representations"]:
        raise ValueError(f"Unregistered classifier or representation: {model}/{representation}")
    y = y.astype(int, copy=False)
    seed = int(seed)
    layout = settings["layouts"][representation]
    if X.shape[1] != layout["columns"]:
        raise ValueError(f"Wrong feature width for {representation}")
    continuous = layout["continuous_columns"]

    inner = _grouped_folds(y, groups, settings["inner_folds"], seed, "Inner search")
    calibrations, excluded = _calibration_options(model, y, groups, inner, settings, seed)
    grid = settings["search_space"][model]
    if {"n_jobs", "n_estimators", "device", "probability", "random_state", "max_iter"} & grid.keys():
        raise ValueError("The search space cannot override fixed resource, probability or seed settings")
    iterations = settings["search_iterations"]
    if math.prod(len(values) for values in grid.values()) < iterations:
        raise ValueError("Search space has fewer hyperparameter sets than requested draws")
    sampled = list(ParameterSampler(grid, n_iter=iterations, random_state=seed))
    # Compare every eligible calibration on the same sampled hyperparameters.
    candidates = [
        {"calibration": [calibration], **{f"pipeline__model__{key}": [value]
                                          for key, value in parameters.items()}}
        for calibration in calibrations for parameters in sampled
    ]
    pipeline = _pipeline(model, continuous, settings, seed)
    estimator = _GroupedClassifier(pipeline, calibrations[0], settings["calibration_folds"], seed)
    search = RandomizedSearchCV(
        estimator, candidates, n_iter=len(candidates), scoring="neg_brier_score", cv=inner,
        random_state=seed, n_jobs=1, error_score="raise", refit=True,
    )
    # With ordinary fit parameters, SearchCV slices calibration_groups along
    # with each training fold, and passes every training group at final refit.
    with config_context(enable_metadata_routing=False), threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        search.fit(X, y, calibration_groups=groups)

    results = search.cv_results_
    trials = [
        dict(params={key.removeprefix("pipeline__model__"): value
                     for key, value in parameters.items() if key != "calibration"},
             calibration=parameters["calibration"], inner_brier=-float(results["mean_test_score"][trial]),
             fold_brier=[-float(results[f"split{fold}_test_score"][trial]) for fold in range(len(inner))],
             rank=int(results["rank_test_score"][trial]))
        for trial, parameters in enumerate(results["params"])
    ]
    selected = trials[search.best_index_]
    details = dict(
        selected_params=selected["params"], calibration=selected["calibration"],
        inner_brier=selected["inner_brier"], calibration_exclusions=excluded,
        seed=seed, counts={
            "outer_train": _counts(y, groups),
            "inner_folds": [dict(fold=fold, train=_counts(y[train], groups[train]),
                                 validation=_counts(y[validation], groups[validation]))
                            for fold, (train, validation) in enumerate(inner)],
        }, trials=trials,
    )
    return search.best_estimator_, details
