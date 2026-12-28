import numpy as np
import pandas as pd
import pytest

from expression_classification.baselines import compute_baselines
from expression_classification.data import CLASS_ORDER


@pytest.fixture
def synthetic():
    """Twenty samples per class; one gene separates the classes, the rest is noise."""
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
            "train": {"sample_ids": [f"s{i}" for i in range(100) if i % 5]},
            "test": {"sample_ids": [f"s{i}" for i in range(100) if not i % 5]},
        }
    }
    return features, labels, manifest


def test_four_baselines_with_aligned_counts(synthetic):
    table = compute_baselines(*synthetic, candidates=5, n_genes=3)
    assert list(table["baseline"]) == [
        "majority", "one_gene", "centroid_all", "logistic_variance"
    ]
    assert (table["test_samples"] == 20).all()
    assert table["errors"].tolist() == pytest.approx(((1 - table["accuracy"]) * 20).tolist())
    assert table.loc[table["baseline"] == "centroid_all", "features"].item() == 12
    # The planted gene separates the classes, so every baseline that can use it is perfect
    # and the majority baseline reaches exactly one fifth.
    assert table.set_index("baseline").loc["majority", "accuracy"] == pytest.approx(0.2)
    assert table.set_index("baseline").loc["one_gene", "errors"] == 0


def test_rejects_overlapping_partitions(synthetic):
    features, labels, manifest = synthetic
    manifest["partitions"]["test"]["sample_ids"].append("s1")
    with pytest.raises(ValueError, match="overlap"):
        compute_baselines(features, labels, manifest)


def test_rejects_unknown_sample_ids(synthetic):
    features, labels, manifest = synthetic
    manifest["partitions"]["test"]["sample_ids"] = ["absent"]
    with pytest.raises(ValueError, match="absent from the matrix"):
        compute_baselines(features, labels, manifest)


def test_rejects_misaligned_labels(synthetic):
    features, labels, manifest = synthetic
    with pytest.raises(ValueError, match="aligned sample IDs"):
        compute_baselines(features, labels.iloc[:-1], manifest)
