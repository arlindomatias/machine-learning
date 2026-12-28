"""Load the trained models of a stage and predict class probabilities."""

from pathlib import Path

import joblib
import pandas as pd

from expression_classification.models import predict_probabilities
from expression_classification.preprocessing import PCAReducer
from expression_classification.training import AutoencoderReducer, load_model

STAGE_MODELS = {
    "initial": ("logistic", "mlp"),
    "extension": ("svm", "forest"),
    "reduction": ("pca", "autoencoder"),
}


def _reduced(directory: Path, name: str, features: pd.DataFrame) -> pd.DataFrame:
    """Reduce standardized features, then scale them with the stored reduced-space scaler.

    Both reducers are loaded through the classes that saved them, so `transform` checks the
    input column names and the encoded shape. Loading `encoder.keras` directly, as this used
    to do, skipped those checks: reordered or renamed columns would have been encoded
    silently and scored as if nothing were wrong.
    """
    if name == "pca":
        reduced = PCAReducer.load(directory / "reducer.joblib").transform(features)
    else:
        reduced = AutoencoderReducer.load(directory / "reducer").transform(features)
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
        # load_model reads metadata.json and stops if the saved class order is not the fixed
        # one, which a bare joblib.load or tf.keras.models.load_model cannot see.
        if stage == "reduction":
            result, _ = load_model(directory / "classifier")
            inputs = _reduced(directory, name, features)
        else:
            result, _ = load_model(directory)
            inputs = features
        probabilities[name] = predict_probabilities(result.model, inputs)
    return probabilities


def all_probabilities(project: Path, features: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return the probabilities of every stage, in model order."""
    probabilities = {}
    for stage in STAGE_MODELS:
        probabilities.update(stage_probabilities(project, stage, features))
    return probabilities
