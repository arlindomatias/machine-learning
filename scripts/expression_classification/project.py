"""Entry-point helpers: project configuration, frozen inputs and file digests."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
import yaml

from expression_classification.data import CLASS_ORDER, load_dataset
from expression_classification.preprocessing import FeaturePreprocessor


def project_directory(description: str, **options) -> tuple[Path, argparse.Namespace]:
    """Parse --project plus any extra option, and return the resolved directory."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--project", required=True, type=Path, help="Project directory holding config.yaml"
    )
    for name, settings in options.items():
        parser.add_argument(f"--{name.replace('_', '-')}", **settings)
    parsed = parser.parse_args()
    return parsed.project.resolve(), parsed


def load_config(project: Path) -> dict:
    config = yaml.safe_load((project / "config.yaml").read_text(encoding="utf-8"))
    if list(config["dataset"]["classes"]) != list(CLASS_ORDER):
        raise ValueError("config.yaml classes must match the fixed class order")
    return config


def load_expression(project: Path, config: dict) -> tuple[pd.DataFrame, pd.Series]:
    """Load and validate the raw matrix from $DATA, verifying the recorded checksums."""
    dataset = config["dataset"]
    return load_dataset(
        dataset=dataset["directory"],
        expected_shape=tuple(dataset["expected_shape"]),
        checksum_file=project / dataset["checksums"],
    )


def file_sha256(path: Path) -> str:
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_manifest(project: Path, config: dict) -> dict:
    path = project / config["split"]["manifest"]
    return json.loads(path.read_text(encoding="utf-8"))


def preprocessing_path(project: Path) -> Path:
    return project / "artifacts" / "preprocessing.joblib"


def load_preprocessor(project: Path) -> FeaturePreprocessor:
    return FeaturePreprocessor.load(preprocessing_path(project))


def encode_labels(labels: pd.Series) -> pd.Series:
    """Map class names to the fixed integer encoding."""
    return pd.Series(
        [list(CLASS_ORDER).index(name) for name in labels],
        index=labels.index,
        name="Class",
    )


def partition(
    features: pd.DataFrame, labels: pd.Series, manifest: dict, name: str
) -> tuple[pd.DataFrame, pd.Series]:
    ids = manifest["partitions"][name]["sample_ids"]
    return features.loc[ids], labels.loc[ids]


def write_json(path: Path, payload: dict) -> str:
    """Write a deterministic JSON record and return its SHA-256."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    contents = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    path.write_bytes(contents)
    return hashlib.sha256(contents).hexdigest()
