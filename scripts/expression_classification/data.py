"""Load validated expression data and freeze stratified sample splits."""

import csv
import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split


CLASS_ORDER = ("BRCA", "COAD", "KIRC", "LUAD", "PRAD")
_INPUT_FILES = ("data.csv", "labels.csv")
# Relative to the project directory, which is the working directory of every rule.
_CHECKSUM_FILE = Path("data") / "raw_checksums.sha256"


def _header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        header = next(csv.reader(handle), None)
    if not header:
        raise ValueError(f"{path.name}: missing sample ID column")
    if any(not name.strip() for name in header[1:]):
        raise ValueError(f"{path.name}: empty column name")
    if len(header[1:]) != len(set(header[1:])):
        raise ValueError(f"{path.name}: duplicate column names")
    return header


def _read_ids(frame: pd.DataFrame, filename: str) -> None:
    ids = frame.index.astype(str)
    if any(not sample_id.strip() for sample_id in ids):
        raise ValueError(f"{filename}: empty sample IDs")
    if ids.has_duplicates:
        raise ValueError(f"{filename}: duplicate sample IDs")
    frame.index = ids
    frame.index.name = "sample_id"


def recorded_checksums(checksum_file: Path | None = None) -> dict[str, str]:
    checksums = {}
    path = Path(checksum_file) if checksum_file is not None else _CHECKSUM_FILE
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 2 or len(parts[0]) != 64:
            raise ValueError(f"Invalid checksum record: {line!r}")
        digest, filename = parts
        if filename in checksums or filename not in _INPUT_FILES:
            raise ValueError(f"Unexpected checksum entry: {filename}")
        try:
            int(digest, 16)
        except ValueError as exc:
            raise ValueError(f"Invalid checksum for {filename}") from exc
        checksums[filename] = digest.lower()
    if set(checksums) != set(_INPUT_FILES):
        raise ValueError("Missing checksum records for data.csv or labels.csv")
    return checksums


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_dataset(
    data_dir: Path | None = None,
    *,
    dataset: str | None = None,
    expected_shape: tuple[int, int] = (801, 20531),
    verify_checksums: bool = True,
    checksum_file: Path | None = None,
) -> tuple[pd.DataFrame, pd.Series]:
    if data_dir is None:
        root = os.environ.get("DATA")
        if not root:
            raise ValueError("Set DATA or provide data_dir")
        if not dataset:
            raise ValueError("Name the dataset directory under DATA")
        data_dir = Path(root) / dataset
    else:
        data_dir = Path(data_dir)

    if verify_checksums:
        for filename, expected in recorded_checksums(checksum_file).items():
            actual = _file_sha256(data_dir / filename)
            if actual != expected:
                raise ValueError(f"{filename}: checksum mismatch")

    data_path = data_dir / "data.csv"
    label_path = data_dir / "labels.csv"
    data_header = _header(data_path)
    label_header = _header(label_path)
    if len(data_header) < 2 or "Class" in data_header[1:]:
        raise ValueError("data.csv: expected named expression features, not Class")
    if label_header[1:] != ["Class"]:
        raise ValueError("labels.csv: expected exactly one Class column")

    features = pd.read_csv(data_path, index_col=0, keep_default_na=False)
    label_frame = pd.read_csv(label_path, index_col=0, keep_default_na=False)
    _read_ids(features, "data.csv")
    _read_ids(label_frame, "labels.csv")

    if set(features.index) != set(label_frame.index):
        raise ValueError("data.csv and labels.csv: sample ID sets do not match")
    if features.shape != expected_shape:
        raise ValueError(
            f"data.csv: expected shape {expected_shape}, found {features.shape}"
        )

    try:
        features = features.apply(pd.to_numeric, errors="raise")
    except (TypeError, ValueError) as exc:
        raise ValueError("data.csv: expression features must be numeric") from exc
    if not np.isfinite(features.to_numpy(dtype=np.float64)).all():
        raise ValueError("data.csv: non-finite expression values")

    labels = label_frame.loc[features.index, "Class"]
    if set(labels.unique()) != set(CLASS_ORDER) or labels.isna().any():
        raise ValueError(f"labels.csv: expected exactly these classes: {CLASS_ORDER}")
    labels.name = "Class"
    return features, labels


def duplicate_expression_profile_count(features: pd.DataFrame) -> int:
    """Count samples repeating an earlier complete expression profile."""
    return int(features.duplicated().sum())


def split_dataset(
    features: pd.DataFrame,
    labels: pd.Series,
    *,
    seed: int = 42,
    train_fraction: float = 0.70,
    validation_fraction: float = 0.15,
    test_fraction: float = 0.15,
) -> dict[str, list[str]]:
    fractions = (train_fraction, validation_fraction, test_fraction)
    if any(not np.isfinite(value) or value <= 0 for value in fractions):
        raise ValueError("Split fractions must be finite and positive")
    if not np.isclose(sum(fractions), 1, rtol=0, atol=1e-12):
        raise ValueError("Split fractions must sum to 1")
    if features.index.has_duplicates or labels.index.has_duplicates:
        raise ValueError("Split sample IDs must be unique")
    if not features.index.equals(labels.index):
        raise ValueError("Features and labels must have aligned sample IDs")
    if set(labels.unique()) != set(CLASS_ORDER):
        raise ValueError(f"Expected exactly these classes: {CLASS_ORDER}")
    if duplicate_expression_profile_count(features):
        raise ValueError("Duplicate expression profiles must be resolved before splitting")

    try:
        train_ids, remaining_ids = train_test_split(
            features.index.to_list(),
            test_size=validation_fraction + test_fraction,
            stratify=labels.to_numpy(),
            random_state=seed,
        )
        remaining_labels = labels.loc[remaining_ids]
        validation_ids, test_ids = train_test_split(
            remaining_ids,
            test_size=test_fraction / (validation_fraction + test_fraction),
            stratify=remaining_labels.to_numpy(),
            random_state=seed,
        )
    except ValueError as exc:
        raise ValueError(f"Cannot create stratified splits: {exc}") from exc

    splits = {
        "train": train_ids,
        "validation": validation_ids,
        "test": test_ids,
    }
    if set().union(*(set(ids) for ids in splits.values())) != set(features.index):
        raise ValueError("Split coverage is incomplete")
    if sum(map(len, splits.values())) != len(features):
        raise ValueError("Split partitions overlap")
    for name, ids in splits.items():
        if set(labels.loc[ids]) != set(CLASS_ORDER):
            raise ValueError(f"{name} split does not contain all five classes")
    return splits


def write_split_manifest(
    path: Path,
    splits: dict[str, list[str]],
    source_checksums: dict[str, str],
    *,
    labels: pd.Series,
    seed: int = 42,
    fractions: tuple[float, float, float] = (0.70, 0.15, 0.15),
) -> str:
    """Return the SHA-256 of the deterministic manifest bytes."""
    if set(splits) != {"train", "validation", "test"}:
        raise ValueError("Splits require train, validation, and test partitions")
    if set(source_checksums) != set(_INPUT_FILES) or any(
        not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None
        for digest in source_checksums.values()
    ):
        raise ValueError("Source checksums require data.csv and labels.csv SHA-256 digests")
    ids = [sample_id for name in ("train", "validation", "test") for sample_id in splits[name]]
    if len(ids) != len(set(ids)):
        raise ValueError("Split partitions contain duplicate sample IDs")
    if labels.index.has_duplicates or set(ids) != set(labels.index):
        raise ValueError("Manifest labels must cover split IDs exactly")
    if set(labels.unique()) != set(CLASS_ORDER):
        raise ValueError(f"Expected exactly these classes: {CLASS_ORDER}")

    partitions = {}
    for name in ("train", "validation", "test"):
        partition = {"sample_ids": splits[name], "count": len(splits[name])}
        counts = labels.loc[splits[name]].value_counts()
        if set(counts.index) != set(CLASS_ORDER):
            raise ValueError(f"{name} split does not contain all five classes")
        partition["class_counts"] = {
            label: int(counts[label]) for label in CLASS_ORDER
        }
        partitions[name] = partition
    manifest = {
        "seed": seed,
        "fractions": dict(zip(("train", "validation", "test"), fractions)),
        "source_checksums": source_checksums,
        "partitions": partitions,
    }
    contents = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8")
    Path(path).write_bytes(contents)
    return hashlib.sha256(contents).hexdigest()
