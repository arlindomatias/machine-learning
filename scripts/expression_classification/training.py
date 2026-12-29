"""Frozen candidate searches using training and validation partitions only."""

import hashlib
import io
import json
import platform
import re
import warnings
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.utils.validation import check_is_fitted

from expression_classification.data import CLASS_ORDER
from expression_classification.models import (
    TF_THREADS, _configure_tensorflow, build_autoencoder, build_forest, build_logistic,
    build_mlp, build_svm, predict_labels, predict_probabilities,
)
from expression_classification.preprocessing import FeaturePreprocessor


LOGISTIC_C = (0.01, 0.1, 1, 10)
MLP_LEARNING_RATES = (0.001, 0.0003)
SVM_CANDIDATES = (
    ("linear", 0.01), ("linear", 0.1), ("linear", 1), ("linear", 10),
    ("rbf", 0.1), ("rbf", 1), ("rbf", 10),
)
FOREST_CANDIDATES = (
    (20, 5), (20, 2), (20, 1),
    (None, 5), (None, 2), (None, 1),
)
SEED = 42


@dataclass
class TrainingResult:
    model: object
    model_type: str
    config: dict
    candidates: list[dict]
    versions: dict


class AutoencoderReducer:
    # `seed` seeds the weight initialization and the batch shuffling only. The internal
    # reconstruction split keeps SEED whatever is passed, so a run with another seed differs
    # from the released one in training alone and not in the data it sees. The released fit
    # uses the default, so its artifacts are unchanged.
    def __init__(self, n_components: int = 50, seed: int = SEED):
        self.n_components = n_components
        self.seed = seed

    @staticmethod
    def _validate_features(features: pd.DataFrame) -> None:
        if not isinstance(features, pd.DataFrame) or features.empty:
            raise ValueError("Features must be a nonempty pandas DataFrame")
        if features.index.has_duplicates:
            raise ValueError("Sample IDs must be unique")
        if features.columns.has_duplicates or any(
            not isinstance(name, str) or not name.strip() for name in features.columns
        ) or "Class" in features.columns:
            raise ValueError("Feature columns must be unique named predictors")
        if any(not pd.api.types.is_numeric_dtype(dtype) for dtype in features.dtypes):
            raise ValueError("Features must be numeric")
        if not np.isfinite(features.to_numpy(dtype=np.float64)).all():
            raise ValueError("Features must be finite")

    def fit(self, training_x: pd.DataFrame, training_y: pd.Series):
        self._validate_features(training_x)
        if (
            not isinstance(self.n_components, int)
            or not 1 <= self.n_components <= training_x.shape[1]
        ):
            raise ValueError("n_components must fit within the input dimension")
        if (
            not isinstance(training_y, pd.Series)
            or training_y.index.has_duplicates
            or not training_y.index.equals(training_x.index)
            or not pd.api.types.is_integer_dtype(training_y.dtype)
            or set(training_y) != set(range(len(CLASS_ORDER)))
        ):
            raise ValueError("Training labels must align and contain five integer classes")
        import tensorflow as tf

        _configure_tensorflow(tf)
        positions = np.arange(len(training_x))
        internal_train, internal_validation = train_test_split(
            positions, test_size=0.1, stratify=training_y.to_numpy(), random_state=SEED
        )
        values = training_x.to_numpy(dtype=np.float32)
        tf.keras.backend.clear_session()
        tf.keras.utils.set_random_seed(self.seed)
        preliminary, _ = build_autoencoder(training_x.shape[1], self.n_components)
        stopping = tf.keras.callbacks.EarlyStopping(
            monitor="val_loss", patience=12, restore_best_weights=True
        )
        preliminary_history = preliminary.fit(
            values[internal_train], values[internal_train],
            validation_data=(values[internal_validation], values[internal_validation]),
            batch_size=32, epochs=100, callbacks=[stopping], verbose=0,
        )
        losses = preliminary_history.history["val_loss"]
        if not losses or not np.isfinite(losses).all():
            raise ValueError("Preliminary validation loss is missing or non-finite")
        selected_epoch = int(np.argmin(losses)) + 1

        tf.keras.backend.clear_session()
        tf.keras.utils.set_random_seed(self.seed)
        final, encoder = build_autoencoder(training_x.shape[1], self.n_components)
        final_history = final.fit(
            values, values, batch_size=32, epochs=selected_epoch, verbose=0
        )
        self.encoder_ = encoder
        self.input_columns_ = training_x.columns.tolist()
        self.internal_train_ids_ = training_x.index[internal_train].tolist()
        self.internal_validation_ids_ = training_x.index[internal_validation].tolist()
        self.selected_epoch_ = selected_epoch
        self.preliminary_history_ = {
            name: [float(value) for value in series]
            for name, series in preliminary_history.history.items()
        }
        self.final_history_ = {
            name: [float(value) for value in series]
            for name, series in final_history.history.items()
        }
        self.versions_ = _versions(tf)
        return self

    def transform(self, features: pd.DataFrame) -> pd.DataFrame:
        if not hasattr(self, "encoder_"):
            raise ValueError("Autoencoder reducer has not been fitted")
        self._validate_features(features)
        if features.columns.tolist() != self.input_columns_:
            raise ValueError("Input feature columns are missing, extra, or reordered")
        values = self.encoder_.predict(features.to_numpy(dtype=np.float32), verbose=0)
        if values.shape != (len(features), self.n_components) or not np.isfinite(values).all():
            raise ValueError("Encoded features must have finite expected dimensions")
        return pd.DataFrame(
            values, index=features.index,
            columns=[f"ae_{index}" for index in range(self.n_components)],
        )

    def save(self, directory: Path) -> None:
        if not hasattr(self, "encoder_"):
            raise ValueError("Autoencoder reducer has not been fitted")
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.encoder_.save(directory / "encoder.keras")
        metadata = {
            "n_components": self.n_components,
            "input_columns": self.input_columns_,
            "internal_train_ids": self.internal_train_ids_,
            "internal_validation_ids": self.internal_validation_ids_,
            "selected_epoch": self.selected_epoch_,
            "preliminary_history": self.preliminary_history_,
            "final_history": self.final_history_,
            "versions": self.versions_,
            "seed": self.seed,
            "batch_size": 32,
            "learning_rate": 0.001,
        }
        (directory / "metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )

    @classmethod
    def load(cls, directory: Path) -> "AutoencoderReducer":
        import tensorflow as tf

        # Inference also partitions work across the pools, so the pinning applies to every
        # path that touches TensorFlow, not only to training.
        _configure_tensorflow(tf)
        directory = Path(directory)
        metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        reducer = cls(metadata["n_components"], metadata.get("seed", SEED))
        reducer.encoder_ = tf.keras.models.load_model(directory / "encoder.keras")
        reducer.input_columns_ = metadata["input_columns"]
        reducer.internal_train_ids_ = metadata["internal_train_ids"]
        reducer.internal_validation_ids_ = metadata["internal_validation_ids"]
        reducer.selected_epoch_ = metadata["selected_epoch"]
        reducer.preliminary_history_ = metadata["preliminary_history"]
        reducer.final_history_ = metadata["final_history"]
        reducer.versions_ = metadata["versions"]
        return reducer


def verify_frozen_inputs(
    train_x: pd.DataFrame,
    validation_x: pd.DataFrame,
    manifest_path: Path,
    preprocessing_path: Path,
    *,
    expected_manifest_sha256: str,
    expected_preprocessing_sha256: str,
) -> tuple[str, str]:
    """Verify frozen training inputs against independently recorded hashes."""
    if not isinstance(train_x, pd.DataFrame) or not isinstance(validation_x, pd.DataFrame):
        raise ValueError("Training and validation inputs must be DataFrames")
    paths = (Path(manifest_path), Path(preprocessing_path))
    expected = (expected_manifest_sha256, expected_preprocessing_sha256)
    contents = []
    hashes = []
    for name, path, digest in zip(("manifest", "preprocessing"), paths, expected):
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None:
            raise ValueError(f"Expected {name} SHA-256 must have 64 hex digits")
        artifact = path.read_bytes()
        actual = hashlib.sha256(artifact).hexdigest()
        if actual != digest.lower():
            raise ValueError(f"Frozen {name} SHA-256 mismatch")
        contents.append(artifact)
        hashes.append(actual)

    manifest = json.loads(contents[0])
    sources = manifest.get("source_checksums")
    if not isinstance(sources, dict) or set(sources) != {"data.csv", "labels.csv"}:
        raise ValueError("Manifest source checksums require data.csv and labels.csv")
    if any(
        not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None
        for digest in sources.values()
    ):
        raise ValueError("Manifest source checksums must be SHA-256 digests")
    partitions = manifest.get("partitions")
    if not isinstance(partitions, dict):
        raise ValueError("Manifest partitions are missing")
    for name, features in (("train", train_x), ("validation", validation_x)):
        partition = partitions.get(name)
        if not isinstance(partition, dict):
            raise ValueError(f"Manifest {name} partition is missing")
        ids = partition.get("sample_ids")
        if (
            not isinstance(ids, list)
            or not ids
            or any(not isinstance(sample_id, str) or not sample_id for sample_id in ids)
            or len(ids) != len(set(ids))
            or partition.get("count") != len(ids)
        ):
            raise ValueError(f"Manifest {name} sample IDs or count are invalid")
        if features.index.has_duplicates or features.index.tolist() != ids:
            raise ValueError(f"{name} sample IDs do not match the frozen manifest order")
    if set(train_x.index) & set(validation_x.index):
        raise ValueError("Training and validation sample IDs overlap")

    bundle = joblib.load(io.BytesIO(contents[1]))
    if not isinstance(bundle, FeaturePreprocessor):
        raise ValueError("Saved preprocessing bundle has the wrong type")
    check_is_fitted(bundle, ["input_columns_", "selected_columns_", "scaler_"])
    original = bundle.input_columns_
    selected = bundle.selected_columns_
    indices = bundle.selected_indices_
    if (
        not isinstance(original, list)
        or not original
        or len(original) != len(set(original))
        or any(not isinstance(column, str) or not column for column in original)
        or not isinstance(selected, list)
        or not selected
        or len(selected) != bundle.n_features
        or len(selected) != len(indices)
        or any(index < 0 or index >= len(original) for index in indices)
        or [original[index] for index in indices] != selected
        or bundle.scaler_.n_features_in_ != len(selected)
        or list(bundle.scaler_.feature_names_in_) != selected
    ):
        raise ValueError("Saved preprocessing input columns or dimension are invalid")
    for name, features in (("train", train_x), ("validation", validation_x)):
        if features.columns.tolist() != selected or features.shape[1] != len(selected):
            raise ValueError(f"{name} features do not match frozen preprocessing columns")
    return hashes[0], hashes[1]


def _versions(tf=None) -> dict:
    versions = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scikit-learn": sklearn.__version__,
    }
    if tf is not None:
        versions["tensorflow"] = tf.__version__
        versions["keras"] = tf.keras.__version__
        versions["tensorflow_threads"] = TF_THREADS
    return versions


def _validate_partitions(train_x, train_y, validation_x, validation_y) -> None:
    for name, features, labels in (
        ("training", train_x, train_y),
        ("validation", validation_x, validation_y),
    ):
        if not isinstance(features, pd.DataFrame) or not isinstance(labels, pd.Series):
            raise ValueError(f"{name} requires DataFrame features and Series labels")
        if features.empty or features.index.has_duplicates or labels.index.has_duplicates:
            raise ValueError(f"{name} must have nonempty, unique sample IDs")
        if not features.index.equals(labels.index):
            raise ValueError(f"{name} features and labels must have aligned sample IDs")
        if not np.isfinite(features.to_numpy(dtype=float)).all():
            raise ValueError(f"{name} features must be finite")
        if not pd.api.types.is_integer_dtype(labels.dtype):
            raise ValueError(f"{name} labels must be integer encoded")
        if set(labels) != set(range(len(CLASS_ORDER))):
            raise ValueError(f"{name} must contain all five encoded classes")
    if set(train_x.index) & set(validation_x.index):
        raise ValueError("Training and validation sample IDs overlap")
    if train_x.columns.tolist() != validation_x.columns.tolist():
        raise ValueError("Training and validation feature columns differ")
    if train_x.columns.has_duplicates or "Class" in train_x.columns:
        raise ValueError("Training feature columns are invalid")


def _score(model, validation_x, validation_y) -> float:
    probabilities = predict_probabilities(model, validation_x)
    labels = predict_labels(probabilities)
    return float(
        f1_score(
            validation_y, labels, labels=list(range(len(CLASS_ORDER))),
            average="macro", zero_division=0,
        )
    )


def train_logistic_candidates(
    train_x: pd.DataFrame,
    train_y: pd.Series,
    validation_x: pd.DataFrame,
    validation_y: pd.Series,
    *,
    grid: tuple = LOGISTIC_C,
) -> TrainingResult:
    _validate_partitions(train_x, train_y, validation_x, validation_y)
    candidates = []
    best_model = None
    best_config = None
    best_score = -1.0
    for c in grid:
        config = {"C": c, "penalty": "l2", "solver": "lbfgs", "max_iter": 2000, "seed": SEED}
        record = {"config": config}
        try:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always", ConvergenceWarning)
                model = build_logistic(c)
                model.fit(train_x, train_y)
            record["warnings"] = [str(w.message) for w in captured]
            score = _score(model, validation_x, validation_y)
            record.update(status="ok", validation_macro_f1=score, history=None)
            if score > best_score:
                best_model, best_config, best_score = model, config, score
        except Exception as exc:
            # The grid is frozen by a protocol, so a candidate that raises is a broken run,
            # not a result. Carrying on would silently select the next candidate: every
            # validation score ties at 1.000, so the order alone would decide and nothing in
            # the released report would say a candidate had failed.
            record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            candidates.append(record)
            raise RuntimeError(f"Candidate {config} of a frozen grid failed: {exc}") from exc
        candidates.append(record)
    return TrainingResult(best_model, "logistic", best_config, candidates, _versions())


def train_svm_candidates(
    train_x: pd.DataFrame,
    train_y: pd.Series,
    validation_x: pd.DataFrame,
    validation_y: pd.Series,
    *,
    grid: tuple = SVM_CANDIDATES,
) -> TrainingResult:
    _validate_partitions(train_x, train_y, validation_x, validation_y)
    candidates = []
    best_model = None
    best_config = None
    best_score = -1.0
    for kernel, c in grid:
        config = {"kernel": kernel, "C": c, "probability": True, "seed": SEED}
        if kernel == "rbf":
            config["gamma"] = "scale"
        record = {"config": config}
        captured = []
        try:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                model = build_svm(kernel, c)
                model.fit(train_x, train_y)
                score = _score(model, validation_x, validation_y)
            record.update(status="ok", validation_macro_f1=score, history=None)
            if score > best_score:
                best_model, best_config, best_score = model, config, score
        except Exception as exc:
            # The grid is frozen by a protocol, so a candidate that raises is a broken run,
            # not a result. Carrying on would silently select the next candidate: every
            # validation score ties at 1.000, so the order alone would decide and nothing in
            # the released report would say a candidate had failed.
            record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            candidates.append(record)
            raise RuntimeError(f"Candidate {config} of a frozen grid failed: {exc}") from exc
        record["warnings"] = [str(w.message) for w in captured]
        candidates.append(record)
    return TrainingResult(best_model, "svm", best_config, candidates, _versions())


def train_forest_candidates(
    train_x: pd.DataFrame,
    train_y: pd.Series,
    validation_x: pd.DataFrame,
    validation_y: pd.Series,
    *,
    grid: tuple = FOREST_CANDIDATES,
) -> TrainingResult:
    _validate_partitions(train_x, train_y, validation_x, validation_y)
    candidates = []
    best_model = None
    best_config = None
    best_score = -1.0
    for depth, leaf in grid:
        config = {
            "n_estimators": 500, "max_features": "sqrt", "max_depth": depth,
            "min_samples_leaf": leaf, "seed": SEED, "n_jobs": 1,
        }
        record = {"config": config}
        captured = []
        try:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                model = build_forest(depth, leaf)
                model.fit(train_x, train_y)
                score = _score(model, validation_x, validation_y)
            record.update(status="ok", validation_macro_f1=score, history=None)
            if score > best_score:
                best_model, best_config, best_score = model, config, score
        except Exception as exc:
            # The grid is frozen by a protocol, so a candidate that raises is a broken run,
            # not a result. Carrying on would silently select the next candidate: every
            # validation score ties at 1.000, so the order alone would decide and nothing in
            # the released report would say a candidate had failed.
            record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            candidates.append(record)
            raise RuntimeError(f"Candidate {config} of a frozen grid failed: {exc}") from exc
        record["warnings"] = [str(w.message) for w in captured]
        candidates.append(record)
    return TrainingResult(best_model, "forest", best_config, candidates, _versions())


def train_mlp_candidates(
    train_x: pd.DataFrame,
    train_y: pd.Series,
    validation_x: pd.DataFrame,
    validation_y: pd.Series,
    *,
    grid: tuple = MLP_LEARNING_RATES,
    seed: int = SEED,
) -> TrainingResult:
    # `seed` seeds the weight initialization and the batch shuffling. The released run uses
    # the default, so passing another one changes nothing about the released models; the seed
    # study (`results/seed_stability.tsv`) is the only caller that does.
    _validate_partitions(train_x, train_y, validation_x, validation_y)
    import tensorflow as tf

    _configure_tensorflow(tf)
    candidates = []
    best_model = None
    best_config = None
    best_score = -1.0
    for rate in grid:
        config = {
            "learning_rate": rate, "hidden_units": [256, 128, 64],
            "dropout": [0.4, 0.3], "batch_size": 32, "max_epochs": 100,
            "patience": 12, "seed": seed, "input_dim": train_x.shape[1],
        }
        record = {"config": config}
        try:
            tf.keras.backend.clear_session()
            tf.keras.utils.set_random_seed(seed)
            model = build_mlp(train_x.shape[1], rate)
            stopping = tf.keras.callbacks.EarlyStopping(
                monitor="val_loss", patience=12, restore_best_weights=True
            )
            history = model.fit(
                train_x.to_numpy(), train_y.to_numpy(),
                validation_data=(validation_x.to_numpy(), validation_y.to_numpy()),
                batch_size=32, epochs=100, callbacks=[stopping], verbose=0,
            )
            record["history"] = {
                key: [float(value) for value in values]
                for key, values in history.history.items()
            }
            score = _score(model, validation_x, validation_y)
            record.update(status="ok", validation_macro_f1=score)
            if score > best_score:
                best_model, best_config, best_score = model, config, score
        except Exception as exc:
            # The grid is frozen by a protocol, so a candidate that raises is a broken run,
            # not a result. Carrying on would silently select the next candidate: every
            # validation score ties at 1.000, so the order alone would decide and nothing in
            # the released report would say a candidate had failed.
            record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            candidates.append(record)
            raise RuntimeError(f"Candidate {config} of a frozen grid failed: {exc}") from exc
        candidates.append(record)
    return TrainingResult(best_model, "mlp", best_config, candidates, _versions(tf))


def save_model(
    result: TrainingResult,
    directory: Path,
    *,
    split_manifest_id: str,
    preprocessing_id: str,
) -> None:
    if result.model_type not in {"logistic", "mlp", "svm", "forest"}:
        raise ValueError("Unknown model type")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    filename = "model.keras" if result.model_type == "mlp" else "model.joblib"
    if result.model_type == "mlp":
        result.model.save(directory / filename)
    else:
        joblib.dump(result.model, directory / filename)
    metadata = {
        "model_type": result.model_type, "model_file": filename,
        "config": result.config, "candidates": result.candidates,
        "versions": result.versions, "class_order": list(CLASS_ORDER),
        "split_manifest_id": split_manifest_id,
        "preprocessing_id": preprocessing_id,
    }
    (directory / "metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )


def load_model(directory: Path) -> tuple[TrainingResult, dict]:
    directory = Path(directory)
    metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
    if metadata["class_order"] != list(CLASS_ORDER):
        raise ValueError("Saved class order does not match the fixed class order")
    if metadata["model_type"] == "mlp":
        import tensorflow as tf

        _configure_tensorflow(tf)
        model = tf.keras.models.load_model(directory / metadata["model_file"])
    elif metadata["model_type"] in {"logistic", "svm", "forest"}:
        model = joblib.load(directory / metadata["model_file"])
    else:
        raise ValueError("Unknown saved model type")
    result = TrainingResult(
        model, metadata["model_type"], metadata["config"],
        metadata["candidates"], metadata["versions"],
    )
    return result, metadata
