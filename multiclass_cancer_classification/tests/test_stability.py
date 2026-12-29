"""The stability analyses must stay descriptive: fast models only, no frozen input touched."""

import numpy as np
import pandas as pd
import pytest

from expression_classification.data import CLASS_ORDER
from expression_classification.stability import (
    learning_curve,
    partition_stability,
    released_settings,
)

SETTINGS = {
    "logistic": {"C": 1.0},
    "mlp": {"learning_rate": 0.001, "seed": 42},
    "svm": {"kernel": "linear", "C": 1.0},
    "forest": {"max_depth": 20, "min_samples_leaf": 5},
    "autoencoder": {"C": 1.0},
}


@pytest.fixture
def synthetic():
    """A hundred samples, five classes, one informative gene among twelve."""
    rng = np.random.default_rng(0)
    labels = pd.Series(
        [name for name in CLASS_ORDER for _ in range(20)],
        index=pd.Index([f"s{i}" for i in range(100)], name="sample_id"),
        name="Class",
    )
    values = rng.normal(size=(100, 12))
    values[:, 3] = np.repeat(np.arange(5) * 10.0, 20)
    features = pd.DataFrame(
        values, index=labels.index, columns=[f"gene_{i}" for i in range(12)]
    )
    manifest = {
        "partitions": {
            "train": {"sample_ids": [f"s{i}" for i in range(100) if i % 5 > 1]},
            "validation": {"sample_ids": [f"s{i}" for i in range(100) if i % 5 == 1]},
            "test": {"sample_ids": [f"s{i}" for i in range(100) if i % 5 == 0]},
        }
    }
    return features, labels, manifest


def test_learning_curve_shrinks_the_training_set_and_the_gene_count(synthetic):
    features, labels, manifest = synthetic
    table = learning_curve(
        features, labels, manifest,
        fractions=[0.25, 1.0], gene_counts=[2, 12], models=["logistic"],
        settings=SETTINGS, released_n_features=12, subsample_seed=7,
    )
    assert len(table) == 4
    sizes = table.query("axis == 'training_fraction'").set_index("value")
    assert sizes.loc[1.0, "train_samples"] == 60
    assert sizes.loc[0.25, "train_samples"] == 15        # 3 of 12 per class, stratified
    genes = table.query("axis == 'n_genes'").set_index("value")
    assert genes.loc[2, "n_features"] == 2
    # The test partition is the frozen one in every regime.
    assert (table["test_samples"] == 20).all()
    assert table["errors"].tolist() == [
        pytest.approx(round((1 - accuracy) * 20)) for accuracy in table["accuracy"]
    ]


def test_learning_curve_refits_preprocessing_inside_each_regime(synthetic):
    """A subsample must not be scored through statistics computed from the rows it drops."""
    features, labels, manifest = synthetic
    altered = features.copy()
    dropped = [
        sample_id for sample_id in manifest["partitions"]["train"]["sample_ids"]
        if sample_id not in _subsample(features, labels, manifest)
    ]
    altered.loc[dropped] = altered.loc[dropped] * 1000

    common = dict(
        fractions=[0.25], gene_counts=[], models=["logistic"], settings=SETTINGS,
        released_n_features=12, subsample_seed=7,
    )
    before = learning_curve(features, labels, manifest, **common)
    after = learning_curve(altered, labels, manifest, **common)
    pd.testing.assert_frame_equal(before, after)


def _subsample(features, labels, manifest):
    """The training ids the 0.25 regime keeps, taken from the function under test."""
    table = learning_curve(
        features, labels, manifest, fractions=[0.25], gene_counts=[], models=["logistic"],
        settings=SETTINGS, released_n_features=12, subsample_seed=7,
    )
    size = int(table["train_samples"].iloc[0])
    rng = np.random.default_rng(7)
    train_labels = labels.loc[manifest["partitions"]["train"]["sample_ids"]]
    chosen = []
    for name in CLASS_ORDER:
        ids = train_labels.index[train_labels == name].to_numpy()
        chosen += sorted(rng.choice(ids, size=max(1, round(0.25 * len(ids))), replace=False))
    assert len(chosen) == size
    return chosen


def test_partitions_are_fresh_disjoint_and_reproducible(synthetic):
    features, labels, _ = synthetic
    table = partition_stability(
        features, labels, count=3, seed_start=1000, split_fractions=[0.70, 0.15, 0.15],
        n_features=12, models=["logistic"], settings=SETTINGS,
    )
    assert list(table["seed"]) == [1000, 1001, 1002]
    assert list(table["partition"]) == [1, 2, 3]
    assert "axis" not in table.columns and "value" not in table.columns
    assert (table["test_samples"] == 15).all()
    again = partition_stability(
        features, labels, count=3, seed_start=1000, split_fractions=[0.70, 0.15, 0.15],
        n_features=12, models=["logistic"], settings=SETTINGS,
    )
    pd.testing.assert_frame_equal(table, again)


def test_unknown_model_and_empty_model_list_are_rejected(synthetic):
    features, labels, manifest = synthetic
    with pytest.raises(ValueError, match="Unknown models"):
        partition_stability(
            features, labels, count=1, seed_start=1, split_fractions=[0.70, 0.15, 0.15],
            n_features=12, models=["pca"], settings=SETTINGS,
        )
    with pytest.raises(ValueError, match="At least one model"):
        learning_curve(
            features, labels, manifest, fractions=[1.0], gene_counts=[], models=[],
            settings=SETTINGS, released_n_features=12, subsample_seed=7,
        )


def test_released_settings_must_come_from_the_validation_records():
    records = {
        "initial": {"models": {"logistic": {"selected_config": {"C": 0.01}},
                               "mlp": {"selected_config": {"learning_rate": 0.001, "seed": 42}}}},
        "extension": {"models": {"svm": {"selected_config": {"kernel": "linear", "C": 0.01}},
                                 "forest": {"selected_config": {"max_depth": 20,
                                                                "min_samples_leaf": 5}}}},
        "reduction": {"models": {"autoencoder": {"selected_config": {"C": 0.01}}}},
    }
    assert released_settings(records)["logistic"]["C"] == 0.01
    records["initial"]["models"]["mlp"]["selected_config"].pop("seed")
    with pytest.raises(ValueError, match="mlp.seed"):
        released_settings(records)
