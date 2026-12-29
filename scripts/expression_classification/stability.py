"""How much of the released numbers is the data, and how much is one run of one split?

Three descriptive analyses, all added on 2026-12-29 after the repository audit (SCI-203,
SCI-204 and the project's own pending list):

* `seed_stability`: the two TensorFlow pipelines refitted under several training seeds, on the
  frozen partitions and through the frozen preprocessing bundle.
* `learning_curve`: the released pipelines refitted on smaller training sets and on fewer
  genes, preprocessing refitted inside each regime.
* `partition_stability`: the whole comparison repeated on fresh stratified partitions.

Nothing here selects anything. Every hyperparameter is read from the released validation
records and passed through as a one-element grid, so each fit uses exactly the released
recipe, and no result of these analyses can reach a released model: the frozen manifest and
the frozen bundle are read, never rewritten, and the rules are leaves of the workflow.
"""

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from expression_classification.data import CLASS_ORDER, split_dataset
from expression_classification.models import predict_labels, predict_probabilities
from expression_classification.preprocessing import FeaturePreprocessor
from expression_classification.training import (
    AutoencoderReducer,
    train_forest_candidates,
    train_logistic_candidates,
    train_mlp_candidates,
    train_svm_candidates,
)

MODEL_NAMES = ("logistic", "mlp", "svm", "forest")


def _encode(labels: pd.Series) -> pd.Series:
    return pd.Series(
        [list(CLASS_ORDER).index(name) for name in labels], index=labels.index, name="Class"
    )


def _score(model, features: pd.DataFrame, truth: pd.Series) -> dict:
    """Macro F1, accuracy and the error count of one fitted model on one partition."""
    from sklearn.metrics import accuracy_score, f1_score

    predicted = predict_labels(predict_probabilities(model, features))
    return {
        "macro_f1": float(
            f1_score(truth, predicted, labels=list(range(len(CLASS_ORDER))),
                     average="macro", zero_division=0)
        ),
        "accuracy": float(accuracy_score(truth, predicted)),
        "errors": int((predicted.to_numpy() != truth.to_numpy()).sum()),
        "test_samples": int(len(truth)),
    }


def _fit(name: str, settings: dict, train_x, train_y, validation_x, validation_y):
    """Fit one released model with its released hyperparameters, as a one-element grid.

    The grid is one element long on purpose: it runs the released training function, so the
    recipe cannot drift from the released one, while nothing is selected here.
    """
    if name == "logistic":
        return train_logistic_candidates(
            train_x, train_y, validation_x, validation_y, grid=(settings["logistic"]["C"],)
        ).model
    if name == "mlp":
        return train_mlp_candidates(
            train_x, train_y, validation_x, validation_y,
            grid=(settings["mlp"]["learning_rate"],), seed=settings["mlp"]["seed"],
        ).model
    if name == "svm":
        svm = settings["svm"]
        return train_svm_candidates(
            train_x, train_y, validation_x, validation_y, grid=((svm["kernel"], svm["C"]),)
        ).model
    if name == "forest":
        forest = settings["forest"]
        return train_forest_candidates(
            train_x, train_y, validation_x, validation_y,
            grid=((forest["max_depth"], forest["min_samples_leaf"]),),
        ).model
    raise ValueError(f"Unknown model: {name}")


def released_settings(validation_records: dict) -> dict:
    """The hyperparameters the released runs selected, read from the validation records.

    Nothing here re-selects: a stability analysis that tuned again would measure tuning and
    not stability. Reading the records also means a changed selection cannot be missed, since
    the key names below must exist exactly as the released code wrote them.
    """
    chosen = {}
    for stage, name in (("initial", "logistic"), ("initial", "mlp"), ("extension", "svm"),
                        ("extension", "forest"), ("reduction", "autoencoder")):
        config = validation_records[stage]["models"][name]["selected_config"]
        chosen[name] = config
    missing = [
        f"{name}.{key}" for name, key in (
            ("logistic", "C"), ("mlp", "learning_rate"), ("mlp", "seed"), ("svm", "kernel"),
            ("svm", "C"), ("forest", "max_depth"), ("forest", "min_samples_leaf"),
            ("autoencoder", "C"),
        ) if key not in chosen[name]
    ]
    if missing:
        raise ValueError(f"Released validation records are missing: {missing}")
    return chosen


def _check_models(models) -> list[str]:
    unknown = [name for name in models if name not in MODEL_NAMES]
    if unknown:
        raise ValueError(f"Unknown models: {unknown}")
    if not models:
        raise ValueError("At least one model is required")
    return list(models)


def _reduced(reducer, train_x, *others):
    """Reduce and standardize, fitting the reduced-space scaler on training rows only."""
    reduced_train = reducer.transform(train_x)
    scaler = StandardScaler().fit(reduced_train)
    return [
        pd.DataFrame(scaler.transform(frame), index=frame.index, columns=frame.columns)
        for frame in (reduced_train, *(reducer.transform(frame) for frame in others))
    ]


def seed_stability(
    train_x: pd.DataFrame,
    train_labels: pd.Series,
    validation_x: pd.DataFrame,
    validation_labels: pd.Series,
    test_x: pd.DataFrame,
    test_labels: pd.Series,
    *,
    seeds,
    settings: dict,
    n_components: int,
) -> pd.DataFrame:
    """Refit the MLP and the autoencoder under several training seeds, everything else fixed.

    The partitions are the frozen ones and the features come from the frozen preprocessing
    bundle, so the seed is the only thing that moves. The released run is the seed that the
    released records name; it is expected to reproduce its published numbers exactly.
    """
    seeds = [int(seed) for seed in seeds]
    if len(set(seeds)) != len(seeds) or not seeds:
        raise ValueError("Seeds must be a nonempty list of distinct integers")
    # The seed the released models were trained with has to be in the list: it is the control
    # that shows this analysis runs the same pipeline, by reproducing the published values.
    released_seed = int(settings["mlp"]["seed"])
    if released_seed not in seeds:
        raise ValueError(f"The released seed {released_seed} must be among the seeds")
    train_y, validation_y, test_y = (
        _encode(train_labels), _encode(validation_labels), _encode(test_labels)
    )

    rows = []
    for seed in seeds:
        mlp = train_mlp_candidates(
            train_x, train_y, validation_x, validation_y,
            grid=(settings["mlp"]["learning_rate"],), seed=seed,
        )
        epochs = len(mlp.candidates[0]["history"]["loss"])
        rows.append({
            "model": "mlp", "seed": seed, "released": seed == released_seed,
            "detail": f"{epochs} epochs", **_score(mlp.model, test_x, test_y),
        })

        reducer = AutoencoderReducer(n_components=n_components, seed=seed).fit(train_x, train_y)
        reduced_train, reduced_validation, reduced_test = _reduced(
            reducer, train_x, validation_x, test_x
        )
        classifier = train_logistic_candidates(
            reduced_train, train_y, reduced_validation, validation_y,
            grid=(settings["autoencoder"]["C"],),
        ).model
        rows.append({
            "model": "autoencoder", "seed": seed, "released": seed == released_seed,
            "detail": f"reducer stopped at epoch {reducer.selected_epoch_}",
            **_score(classifier, reduced_test, test_y),
        })
    return pd.DataFrame(rows)


def learning_curve(
    features: pd.DataFrame,
    labels: pd.Series,
    manifest: dict,
    *,
    fractions,
    gene_counts,
    models,
    settings: dict,
    released_n_features: int,
    subsample_seed: int,
) -> pd.DataFrame:
    """Score the released models on smaller training sets and on fewer genes.

    Preprocessing is refitted inside every regime, on that regime's training rows only, so a
    smaller training set never sees statistics computed from samples it does not contain. The
    validation partition keeps its frozen membership, because it only provides early stopping
    here; the test partition is the frozen one throughout.
    """
    models = _check_models(models)
    fractions = [float(value) for value in fractions]
    gene_counts = [int(value) for value in gene_counts]
    if any(not 0 < value <= 1 for value in fractions):
        raise ValueError("Training fractions must lie in (0, 1]")
    if any(value < 1 for value in gene_counts):
        raise ValueError("Gene counts must be positive")

    train_ids = manifest["partitions"]["train"]["sample_ids"]
    validation_ids = manifest["partitions"]["validation"]["sample_ids"]
    test_ids = manifest["partitions"]["test"]["sample_ids"]
    train_labels = labels.loc[train_ids]

    rows = []
    for fraction in fractions:
        ids = _stratified_subsample(train_labels, fraction, subsample_seed)
        rows += _regime(
            features, labels, ids, validation_ids, test_ids, models, settings,
            n_features=released_n_features, axis="training_fraction", value=fraction,
        )
    for count in gene_counts:
        rows += _regime(
            features, labels, train_ids, validation_ids, test_ids, models, settings,
            n_features=count, axis="n_genes", value=count,
        )
    return pd.DataFrame(rows)


def _stratified_subsample(labels: pd.Series, fraction: float, seed: int) -> list[str]:
    """A class-stratified subset of the training ids, at least one sample per class."""
    rng = np.random.default_rng(seed)
    chosen = []
    for name in CLASS_ORDER:
        ids = labels.index[labels == name].to_numpy()
        size = max(1, int(round(fraction * len(ids))))
        chosen += sorted(rng.choice(ids, size=size, replace=False).tolist())
    if len(chosen) < len(CLASS_ORDER):
        raise ValueError("Subsample must contain every class")
    return chosen


def _regime(
    features, labels, train_ids, validation_ids, test_ids, models, settings, *,
    n_features, axis, value,
) -> list[dict]:
    """Refit preprocessing on these training rows, then fit and score every model."""
    preprocessor = FeaturePreprocessor(n_features=n_features).fit(features.loc[train_ids])
    train_x = preprocessor.transform(features.loc[train_ids])
    validation_x = preprocessor.transform(features.loc[validation_ids])
    test_x = preprocessor.transform(features.loc[test_ids])
    train_y = _encode(labels.loc[train_ids])
    validation_y = _encode(labels.loc[validation_ids])
    test_y = _encode(labels.loc[test_ids])

    rows = []
    for name in models:
        model = _fit(name, settings, train_x, train_y, validation_x, validation_y)
        rows.append({
            "axis": axis, "value": value, "model": name,
            "train_samples": len(train_ids), "n_features": n_features,
            **_score(model, test_x, test_y),
        })
    return rows


def partition_stability(
    features: pd.DataFrame,
    labels: pd.Series,
    *,
    count: int,
    seed_start: int,
    split_fractions,
    n_features: int,
    models,
    settings: dict,
) -> pd.DataFrame:
    """Repeat the comparison on fresh stratified partitions, one row per partition and model.

    Each partition is drawn with the released fractions and a seed of its own, preprocessing
    is refitted on its training rows, every model is fitted with the released
    hyperparameters, and the partition's own test rows are scored. The frozen partition is
    never replaced: it stays on disk and keeps every released number.
    """
    models = _check_models(models)
    if not isinstance(count, int) or count < 1:
        raise ValueError("Partition count must be a positive integer")
    train_fraction, validation_fraction, test_fraction = (float(v) for v in split_fractions)

    rows = []
    for index in range(count):
        seed = seed_start + index
        splits = split_dataset(
            features, labels, seed=seed,
            train_fraction=train_fraction,
            validation_fraction=validation_fraction,
            test_fraction=test_fraction,
        )
        for row in _regime(
            features, labels, splits["train"], splits["validation"], splits["test"],
            models, settings, n_features=n_features, axis="partition", value=seed,
        ):
            row.update(partition=index + 1, seed=seed)
            rows.append(row)
    table = pd.DataFrame(rows)
    return table.drop(columns=["axis", "value"])
