import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from expression_classification import data


_CHECKSUMS = {"data.csv": "a" * 64, "labels.csv": "B" * 64}


@pytest.fixture
def dataset(tmp_path):
    ids = [f"sample_{number:03d}" for number in range(100)]
    features = pd.DataFrame(
        {
            "gene_0": np.arange(100, dtype=float),
            "gene_1": np.arange(100, dtype=float) * 2,
            "gene_2": np.arange(100, dtype=float) % 7,
        },
        index=pd.Index(ids, name="sample"),
    )
    labels = pd.DataFrame(
        {"Class": [data.CLASS_ORDER[number % 5] for number in range(100)]},
        index=pd.Index(ids, name="sample"),
    )
    features.to_csv(tmp_path / "data.csv")
    labels.to_csv(tmp_path / "labels.csv")
    return tmp_path, features, labels


def test_load_aligns_shuffled_labels(dataset):
    directory, features, labels = dataset
    labels.sample(frac=1, random_state=12).to_csv(directory / "labels.csv")

    loaded_features, loaded_labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )

    assert loaded_features.index.tolist() == features.index.tolist()
    assert loaded_features.columns.tolist() == features.columns.tolist()
    assert loaded_labels.tolist() == labels["Class"].tolist()
    assert loaded_labels.index.equals(loaded_features.index)


def test_unnamed_id_columns_are_accepted(dataset):
    directory, _, _ = dataset
    for filename in ("data.csv", "labels.csv"):
        path = directory / filename
        contents = path.read_text().replace("sample,", ",", 1)
        path.write_text(contents)
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    assert features.index.equals(labels.index)


@pytest.mark.parametrize("filename", ["data.csv", "labels.csv"])
def test_duplicate_ids_fail(dataset, filename):
    directory, features, labels = dataset
    frame = features if filename == "data.csv" else labels
    frame.index = frame.index.to_list()[:-1] + [frame.index[0]]
    frame.index.name = "sample"
    frame.to_csv(directory / filename)
    with pytest.raises(ValueError, match="duplicate sample IDs"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


@pytest.mark.parametrize("filename", ["data.csv", "labels.csv"])
def test_empty_ids_fail(dataset, filename):
    directory, features, labels = dataset
    frame = features if filename == "data.csv" else labels
    frame.index = frame.index.to_list()[:-1] + [""]
    frame.index.name = "sample"
    frame.to_csv(directory / filename)
    with pytest.raises(ValueError, match="empty sample IDs"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_missing_id_fails(dataset):
    directory, _, labels = dataset
    labels = labels.rename(index={labels.index[-1]: "unknown_id"})
    labels.to_csv(directory / "labels.csv")
    with pytest.raises(ValueError, match="sample ID sets do not match"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_fails(dataset, value):
    directory, features, _ = dataset
    features.iloc[0, 0] = value
    features.to_csv(directory / "data.csv")
    with pytest.raises(ValueError, match="non-finite"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_wrong_shape_fails(dataset):
    directory, _, _ = dataset
    with pytest.raises(ValueError, match="expected shape"):
        data.load_dataset(directory, expected_shape=(801, 20531), verify_checksums=False)


def test_wrong_classes_fail(dataset):
    directory, _, labels = dataset
    labels.iloc[0, 0] = "OTHER"
    labels.to_csv(directory / "labels.csv")
    with pytest.raises(ValueError, match="expected exactly these classes"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_exact_class_column_required(dataset):
    directory, _, labels = dataset
    labels.rename(columns={"Class": "Label"}).to_csv(directory / "labels.csv")
    with pytest.raises(ValueError, match="exactly one Class"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_duplicate_feature_names_fail(dataset):
    directory, _, _ = dataset
    path = directory / "data.csv"
    contents = path.read_text().replace("gene_1", "gene_0", 1)
    path.write_text(contents)
    with pytest.raises(ValueError, match="duplicate column names"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_nonnumeric_expression_fails(dataset):
    directory, features, _ = dataset
    features["gene_0"] = features["gene_0"].astype(object)
    features.iloc[0, 0] = "bad"
    features.to_csv(directory / "data.csv")
    with pytest.raises(ValueError, match="must be numeric"):
        data.load_dataset(directory, expected_shape=(100, 3), verify_checksums=False)


def test_checksum_mismatch(dataset, tmp_path, monkeypatch):
    directory, _, _ = dataset
    checksum_path = tmp_path / "checksums.sha256"
    checksum_path.write_text(
        "0" * 64 + "  data.csv\n" + "1" * 64 + "  labels.csv\n"
    )
    monkeypatch.setattr(data, "_CHECKSUM_FILE", checksum_path)
    with pytest.raises(ValueError, match="data.csv: checksum mismatch"):
        data.load_dataset(directory, expected_shape=(100, 3))


def test_default_data_directory(dataset, tmp_path, monkeypatch):
    directory, _, _ = dataset
    parent = tmp_path / "external"
    parent.mkdir()
    nested = parent / "multiclass_cancer_classification"
    nested.mkdir()
    for name in ("data.csv", "labels.csv"):
        (nested / name).write_bytes((directory / name).read_bytes())
    monkeypatch.setenv("DATA", str(parent))
    features, labels = data.load_dataset(
        dataset="multiclass_cancer_classification",
        expected_shape=(100, 3),
        verify_checksums=False,
    )
    assert features.shape == (100, 3)
    assert len(labels) == 100


def test_stratified_splits_cover_ids_and_repeat(dataset):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    assert splits == data.split_dataset(features, labels)
    assert {name: len(ids) for name, ids in splits.items()} == {
        "train": 70,
        "validation": 15,
        "test": 15,
    }
    assert set(splits["train"]).isdisjoint(splits["validation"])
    assert set(splits["train"]).isdisjoint(splits["test"])
    assert set(splits["validation"]).isdisjoint(splits["test"])
    assert set().union(*(set(ids) for ids in splits.values())) == set(features.index)
    for ids in splits.values():
        assert set(labels.loc[ids]) == set(data.CLASS_ORDER)


def test_split_rejects_unaligned_labels(dataset):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    with pytest.raises(ValueError, match="aligned sample IDs"):
        data.split_dataset(features, labels.iloc[::-1])


def test_split_rejects_duplicate_expression_profiles(dataset):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    features.iloc[-1] = features.iloc[0]
    with pytest.raises(ValueError, match="Duplicate expression profiles"):
        data.split_dataset(features, labels)


def test_manifest_is_deterministic_and_counts_classes(dataset, tmp_path):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    path = tmp_path / "manifest.json"
    digest = data.write_split_manifest(
        path, splits, _CHECKSUMS, labels=labels
    )
    assert digest == hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == data.write_split_manifest(
        path, splits, dict(reversed(list(_CHECKSUMS.items()))), labels=labels
    )
    manifest = json.loads(path.read_text())
    assert manifest["partitions"]["train"]["count"] == 70
    assert manifest["partitions"]["train"]["class_counts"] == {
        label: 14 for label in data.CLASS_ORDER
    }
    assert manifest["partitions"]["test"]["sample_ids"] == splits["test"]


def test_manifest_requires_labels(dataset, tmp_path):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    path = tmp_path / "manifest.json"
    with pytest.raises(TypeError, match="labels"):
        data.write_split_manifest(path, splits, _CHECKSUMS)
    assert not path.exists()


@pytest.mark.parametrize("change", ["missing", "extra", "duplicate"])
def test_manifest_rejects_inexact_label_ids(dataset, tmp_path, change):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    if change == "missing":
        labels = labels.iloc[:-1]
    elif change == "extra":
        labels = pd.concat([labels, pd.Series(["BRCA"], index=["unknown"])])
    else:
        labels = pd.concat([labels, labels.iloc[:1]])
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="cover split IDs exactly"):
        data.write_split_manifest(path, splits, _CHECKSUMS, labels=labels)
    assert not path.exists()


def test_manifest_rejects_split_without_every_class(dataset, tmp_path):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    moved = [sample_id for sample_id in splits["train"] if labels[sample_id] == "BRCA"]
    splits["train"] = [sample_id for sample_id in splits["train"] if sample_id not in moved]
    splits["validation"].extend(moved)
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="train split does not contain all five classes"):
        data.write_split_manifest(path, splits, _CHECKSUMS, labels=labels)
    assert not path.exists()


@pytest.mark.parametrize(
    "checksums",
    [
        {"data.csv": "a" * 64},
        {"data.csv": "a" * 64, "labels.csv": "b" * 64, "other.csv": "c" * 64},
        {"data.csv": "x" * 64, "labels.csv": "b" * 64},
        {"data.csv": "a" * 63, "labels.csv": "b" * 64},
        {"data.csv": None, "labels.csv": "b" * 64},
    ],
)
def test_manifest_rejects_invalid_source_checksums(dataset, tmp_path, checksums):
    directory, _, _ = dataset
    features, labels = data.load_dataset(
        directory, expected_shape=(100, 3), verify_checksums=False
    )
    splits = data.split_dataset(features, labels)
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="Source checksums"):
        data.write_split_manifest(path, splits, checksums, labels=labels)
    assert not path.exists()


def test_duplicate_expression_profiles_count():
    features = pd.DataFrame({"a": [1, 1, 2, 1], "b": [2, 2, 3, 2]})
    assert data.duplicate_expression_profile_count(features) == 2
