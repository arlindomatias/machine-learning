"""Model construction and probability predictions."""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from expression_classification.data import CLASS_ORDER


def build_logistic(c: float) -> LogisticRegression:
    return LogisticRegression(
        C=c, penalty="l2", solver="lbfgs", max_iter=2000, random_state=42
    )


def build_svm(kernel: str, c: float) -> SVC:
    settings = {
        "C": c, "kernel": kernel, "probability": True, "random_state": 42
    }
    if kernel == "rbf":
        settings["gamma"] = "scale"
    return SVC(**settings)


def build_forest(max_depth: int | None, min_samples_leaf: int) -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=500, max_features="sqrt", max_depth=max_depth,
        min_samples_leaf=min_samples_leaf, random_state=42, n_jobs=1,
    )


def build_mlp(input_dim: int, learning_rate: float):
    import tensorflow as tf

    model = tf.keras.Sequential(
        [
            tf.keras.layers.Input(shape=(input_dim,)),
            tf.keras.layers.Dense(256, activation="relu"),
            tf.keras.layers.Dropout(0.4),
            tf.keras.layers.Dense(128, activation="relu"),
            tf.keras.layers.Dropout(0.3),
            tf.keras.layers.Dense(64, activation="relu"),
            tf.keras.layers.Dense(5, activation="softmax"),
        ]
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
    )
    return model


def build_autoencoder(input_dim: int, n_components: int = 50):
    import tensorflow as tf

    inputs = tf.keras.Input(shape=(input_dim,))
    hidden = tf.keras.layers.Dense(256, activation="relu")(inputs)
    hidden = tf.keras.layers.Dense(128, activation="relu")(hidden)
    bottleneck = tf.keras.layers.Dense(n_components, activation="linear")(hidden)
    encoder = tf.keras.Model(inputs, bottleneck)
    hidden = tf.keras.layers.Dense(128, activation="relu")(bottleneck)
    hidden = tf.keras.layers.Dense(256, activation="relu")(hidden)
    reconstruction = tf.keras.layers.Dense(input_dim, activation="linear")(hidden)
    autoencoder = tf.keras.Model(inputs, reconstruction)
    autoencoder.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.001),
        loss="mean_squared_error",
    )
    return autoencoder, encoder


def predict_probabilities(model, features: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(features, pd.DataFrame):
        raise ValueError("Features must be a pandas DataFrame")
    if hasattr(model, "predict_proba"):
        classes = np.asarray(model.classes_)
        if not np.array_equal(classes, np.arange(len(CLASS_ORDER))):
            raise ValueError("Model classes do not match the fixed class order")
        values = model.predict_proba(features)
    else:
        values = model.predict(features.to_numpy(), verbose=0)
    values = np.asarray(values)
    if values.shape != (len(features), len(CLASS_ORDER)):
        raise ValueError("Predictions must have five probabilities per sample")
    if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
        raise ValueError("Predictions must contain finite probabilities in [0, 1]")
    if not np.allclose(values.sum(axis=1), 1, rtol=0, atol=1e-6):
        raise ValueError("Prediction probabilities must sum to one")
    return pd.DataFrame(values, index=features.index, columns=CLASS_ORDER)


def predict_labels(probabilities: pd.DataFrame) -> pd.Series:
    if probabilities.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Probability columns must match the fixed class order")
    values = probabilities.to_numpy()
    if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
        raise ValueError("Predictions must contain finite probabilities in [0, 1]")
    if not np.allclose(values.sum(axis=1), 1, rtol=0, atol=1e-6):
        raise ValueError("Prediction probabilities must sum to one")
    return pd.Series(values.argmax(axis=1), index=probabilities.index, name="prediction")
