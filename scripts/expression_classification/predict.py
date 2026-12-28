"""Load the trained models of a stage and predict class probabilities."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from expression_classification.models import predict_probabilities
from expression_classification.preprocessing import PCAReducer

STAGE_MODELS = {
    "initial": ("logistic", "mlp"),
    "extension": ("svm", "forest"),
    "reduction": ("pca", "autoencoder"),
}


def _reduced(directory: Path, name: str, features: pd.DataFrame) -> pd.DataFrame:
    """Reduce standardized features, then scale them with the stored reduced-space scaler."""
    if name == "pca":
        reduced = PCAReducer.load(directory / "reducer.joblib").transform(features)
    else:
        import tensorflow as tf

        encoder = tf.keras.models.load_model(directory / "reducer" / "encoder.keras")
        values = encoder.predict(features.to_numpy(dtype=np.float32), verbose=0)
        reduced = pd.DataFrame(
            values,
            index=features.index,
            columns=[f"ae_{index}" for index in range(values.shape[1])],
        )
    scaler = joblib.load(directory / "reduced_scaler.joblib")
    return pd.DataFrame(
        scaler.transform(reduced), index=reduced.index, columns=reduced.columns
    )


def stage_probabilities(
    project: Path, stage: str, features: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Return {model name: five-class probabilities} for one training stage."""
    artifacts = project / "artifacts" / stage
    probabilities = {}
    for name in STAGE_MODELS[stage]:
        directory = artifacts / name
        if stage == "reduction":
            model = joblib.load(directory / "classifier" / "model.joblib")
            inputs = _reduced(directory, name, features)
        elif name == "mlp":
            import tensorflow as tf

            model = tf.keras.models.load_model(directory / "model.keras")
            inputs = features
        else:
            model = joblib.load(directory / "model.joblib")
            inputs = features
        probabilities[name] = predict_probabilities(model, inputs)
    return probabilities


def all_probabilities(project: Path, features: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return the probabilities of every stage, in model order."""
    probabilities = {}
    for stage in STAGE_MODELS:
        probabilities.update(stage_probabilities(project, stage, features))
    return probabilities
