"""End-to-end checks of the split and preprocessing entry points on synthetic data.

The unit tests fit a preprocessor on a training frame and then call `transform` on other
data, which cannot fail for leakage: `transform` has no way to change a fitted statistic.
These tests run the real scripts over a real project directory, then change the test-partition
rows of the raw matrix and run preprocessing again. If any test row reached the fit, the
bundle digest would move and the frozen gate would stop the run.

No dataset is downloaded. Everything is generated here and thrown away with the tmp_path.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import yaml

from expression_classification.data import CLASS_ORDER

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "expression_classification"
SAMPLES_PER_CLASS = 20
N_FEATURES = 30
N_SELECTED = 10


def _write_dataset(directory: Path) -> None:
    rng = np.random.default_rng(7)
    ids = [f"s{i:03d}" for i in range(SAMPLES_PER_CLASS * len(CLASS_ORDER))]
    labels = [name for name in CLASS_ORDER for _ in range(SAMPLES_PER_CLASS)]
    values = rng.normal(size=(len(ids), N_FEATURES))
    # A few informative columns, so the classes are separable and nothing degenerates.
    values[:, :3] += np.repeat(np.arange(len(CLASS_ORDER)) * 4.0, SAMPLES_PER_CLASS)[:, None]
    # Give the columns distinct variances, so the selection has a unique answer.
    values *= np.linspace(1, 3, N_FEATURES)
    directory.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        values, index=pd.Index(ids, name="sample_id"),
        columns=[f"gene_{i}" for i in range(N_FEATURES)],
    ).to_csv(directory / "data.csv")
    pd.DataFrame({"Class": labels}, index=pd.Index(ids, name="sample_id")).to_csv(
        directory / "labels.csv"
    )


def _write_checksums(project: Path, data_dir: Path) -> None:
    lines = []
    for name in ("data.csv", "labels.csv"):
        digest = hashlib.sha256((data_dir / name).read_bytes()).hexdigest()
        lines.append(f"{digest}  {name}")
    (project / "data").mkdir(parents=True, exist_ok=True)
    (project / "data" / "raw_checksums.sha256").write_text("\n".join(lines) + "\n")


def _write_config(project: Path, data_dir: Path, **frozen: str) -> None:
    config = {
        "dataset": {
            "directory": data_dir.name,
            "checksums": "data/raw_checksums.sha256",
            "expected_shape": [SAMPLES_PER_CLASS * len(CLASS_ORDER), N_FEATURES],
            "classes": list(CLASS_ORDER),
        },
        "split": {"seed": 42, "fractions": [0.70, 0.15, 0.15],
                  "manifest": "data/split_manifest.json"},
        "preprocessing": {"n_features": N_SELECTED},
        "frozen": {"manifest_sha256": "0" * 64, "preprocessing_sha256": "0" * 64, **frozen},
    }
    (project / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False))


def _run(script: str, project: Path, data_root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), "--project", str(project)],
        capture_output=True, text=True,
        env={**os.environ, "DATA": str(data_root), "PYTHONPATH": str(SCRIPTS.parent)},
    )


def _measured_digest(output: str) -> str:
    """Pull the digest the script measured out of its own failure message."""
    match = re.search(r"\b([0-9a-f]{64})\b instead of", output)
    assert match, output
    return match.group(1)


@pytest.fixture
def project(tmp_path: Path) -> tuple[Path, Path]:
    """A project whose frozen digests are the ones its own entry points produce."""
    data_root = tmp_path / "datasets"
    data_dir = data_root / "synthetic"
    folder = tmp_path / "project"
    folder.mkdir()
    _write_dataset(data_dir)
    _write_checksums(folder, data_dir)
    _write_config(folder, data_dir)

    # The placeholder digest must be rejected, which is the gate doing its job, and the
    # message must name the digest the run measured.
    failed = _run("make_splits.py", folder, data_root)
    assert failed.returncode != 0
    manifest_sha = _measured_digest(failed.stderr)
    assert not (folder / "data" / "split_manifest.json").exists()
    assert not (folder / "data" / "split_manifest.json.pending").exists()

    _write_config(folder, data_dir, manifest_sha256=manifest_sha)
    assert _run("make_splits.py", folder, data_root).returncode == 0

    failed = _run("fit_preprocessing.py", folder, data_root)
    assert failed.returncode != 0
    bundle_sha = _measured_digest(failed.stderr)
    assert not (folder / "artifacts" / "preprocessing.joblib").exists()

    _write_config(folder, data_dir, manifest_sha256=manifest_sha,
                  preprocessing_sha256=bundle_sha)
    assert _run("fit_preprocessing.py", folder, data_root).returncode == 0
    return folder, data_root


def test_split_covers_every_sample_once(project):
    folder, _ = project
    manifest = json.loads((folder / "data" / "split_manifest.json").read_text())
    ids = [sid for part in manifest["partitions"].values() for sid in part["sample_ids"]]
    assert len(ids) == len(set(ids)) == SAMPLES_PER_CLASS * len(CLASS_ORDER)
    counts = {name: part["count"] for name, part in manifest["partitions"].items()}
    assert counts == {"train": 70, "validation": 15, "test": 15}


def test_preprocessing_ignores_the_test_rows(project):
    """Change every test row beyond recognition; the fitted bundle must not move."""
    folder, data_root = project
    bundle = folder / "artifacts" / "preprocessing.joblib"
    before = bundle.read_bytes()
    manifest = json.loads((folder / "data" / "split_manifest.json").read_text())
    test_ids = manifest["partitions"]["test"]["sample_ids"]

    data_dir = data_root / "synthetic"
    frame = pd.read_csv(data_dir / "data.csv", index_col=0)
    frame.loc[test_ids] = frame.loc[test_ids] * 1000 + 500
    frame.to_csv(data_dir / "data.csv")
    _write_checksums(folder, data_dir)

    result = _run("fit_preprocessing.py", folder, data_root)
    assert result.returncode == 0, result.stderr
    assert bundle.read_bytes() == before


def test_preprocessing_follows_the_training_rows(project):
    """The same change applied to training rows must move the bundle, or the test above
    would pass for a preprocessor that reads nothing at all."""
    folder, data_root = project
    bundle = folder / "artifacts" / "preprocessing.joblib"
    before = joblib.load(bundle)
    manifest = json.loads((folder / "data" / "split_manifest.json").read_text())
    train_ids = manifest["partitions"]["train"]["sample_ids"]

    data_dir = data_root / "synthetic"
    frame = pd.read_csv(data_dir / "data.csv", index_col=0)
    frame.loc[train_ids] = frame.loc[train_ids] * 1000 + 500
    frame.to_csv(data_dir / "data.csv")
    _write_checksums(folder, data_dir)

    result = _run("fit_preprocessing.py", folder, data_root)
    assert result.returncode != 0
    assert "Preprocessing SHA-256 changed" in result.stderr
    # The gate refused the new bundle and left the frozen one in place.
    assert joblib.load(bundle).selected_columns_ == before.selected_columns_
