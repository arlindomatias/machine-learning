"""Generate all pending model-analysis figures from frozen artifacts."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from src.data import CLASS_ORDER, load_dataset, split_dataset
from src.figures import (
    plot_calibration,
    plot_feature_importance,
    plot_model_comparison,
    plot_per_class_metrics,
    plot_pca_scree,
    plot_precision_recall_curves,
    plot_probability_histogram,
    plot_roc_curves,
    plot_training_history,
)
from src.models import predict_probabilities
from src.preprocessing import FeaturePreprocessor, PCAReducer

ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "plots"
ARTIFACTS = ROOT / "artifacts"
ARTIFACT_PREFIX = "2b31dea12a71"


def _load_test_split(features: pd.DataFrame, labels: pd.Series):
    manifest = json.loads((ROOT / "data" / "split_manifest.json").read_text(encoding="utf-8"))
    test_ids = manifest["partitions"]["test"]["sample_ids"]
    return features.loc[test_ids], labels.loc[test_ids]


def _load_models():
    models = {}
    # Initial models
    logistic_dir = ARTIFACTS / f"initial_{ARTIFACT_PREFIX}" / "logistic"
    mlp_dir = ARTIFACTS / f"initial_{ARTIFACT_PREFIX}" / "mlp"
    models["logistic"] = joblib.load(logistic_dir / "model.joblib")
    import tensorflow as tf
    models["mlp"] = tf.keras.models.load_model(mlp_dir / "model.keras")

    # Extension models
    ext_dir = ARTIFACTS / f"extension_{ARTIFACT_PREFIX}"
    models["svm"] = joblib.load(ext_dir / "svm" / "model.joblib")
    models["forest"] = joblib.load(ext_dir / "forest" / "model.joblib")

    # Reduction models
    red_dir = ARTIFACTS / f"reduction_{ARTIFACT_PREFIX}"
    models["pca"] = joblib.load(red_dir / "pca" / "classifier" / "model.joblib")
    models["autoencoder"] = joblib.load(red_dir / "autoencoder" / "classifier" / "model.joblib")
    return models


def main():
    PLOTS.mkdir(parents=True, exist_ok=True)
    data_dir = None  # uses DATA env var
    features, labels = load_dataset(data_dir)

    preprocessor = FeaturePreprocessor.load(ARTIFACTS / f"preprocessing_{ARTIFACT_PREFIX}.joblib")
    test_features, test_labels = _load_test_split(features, labels)
    test_x = preprocessor.transform(test_features)

    # Encode test labels as integers for models trained on encoded labels
    encoded_labels = pd.Series(
        [list(CLASS_ORDER).index(name) for name in test_labels],
        index=test_labels.index,
        name="Class",
    )

    models = _load_models()
    red_dir = ARTIFACTS / f"reduction_{ARTIFACT_PREFIX}"
    probabilities_by_model = {}
    for name, model in models.items():
        if name in {"pca", "autoencoder"}:
            reduced_dir = ARTIFACTS / f"reduction_{ARTIFACT_PREFIX}" / name
            reducer_path = (
                reduced_dir / "reducer.joblib"
                if name == "pca"
                else reduced_dir / "reducer" / "encoder.keras"
            )
            scaler_path = reduced_dir / "reduced_scaler.joblib"
            scaler = joblib.load(scaler_path)
            if name == "pca":
                reducer = PCAReducer.load(reducer_path)
                reduced = reducer.transform(test_x)
            else:
                import tensorflow as tf

                encoder = tf.keras.models.load_model(reducer_path)
                values = encoder.predict(test_x.to_numpy(dtype=np.float32), verbose=0)
                reduced = pd.DataFrame(
                    values, index=test_x.index,
                    columns=[f"ae_{i}" for i in range(values.shape[1])],
                )
            scaled = scaler.transform(reduced)
            scaled = pd.DataFrame(scaled, index=reduced.index, columns=reduced.columns)
            probabilities_by_model[name] = predict_probabilities(model, scaled)
        else:
            probabilities_by_model[name] = predict_probabilities(model, test_x)

    metrics_by_model = {}
    for name, probabilities in probabilities_by_model.items():
        predicted = probabilities.idxmax(axis=1)
        from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support
        precision, recall, f1, support = precision_recall_fscore_support(
            test_labels, predicted, labels=CLASS_ORDER, zero_division=0
        )
        metrics_by_model[name] = {
            "accuracy": float(accuracy_score(test_labels, predicted)),
            "macro_f1": float(f1_score(test_labels, predicted, labels=CLASS_ORDER, average="macro", zero_division=0)),
            "per_class": {
                cls: {
                    "precision": float(precision[i]),
                    "recall": float(recall[i]),
                    "f1": float(f1[i]),
                    "support": int(support[i]),
                }
                for i, cls in enumerate(CLASS_ORDER)
            },
        }

    # 1. ROC curves
    fig = plot_roc_curves(test_labels, probabilities_by_model)
    fig.savefig(PLOTS / "roc_curves.png", dpi=150)
    import matplotlib.pyplot as plt
    plt.close(fig)

    # 2. Precision-recall curves
    fig = plot_precision_recall_curves(test_labels, probabilities_by_model)
    fig.savefig(PLOTS / "precision_recall_curves.png", dpi=150)
    plt.close(fig)

    # 3. Model comparison
    fig = plot_model_comparison(metrics_by_model)
    fig.savefig(PLOTS / "model_comparison.png", dpi=150)
    plt.close(fig)

    # 4. Per-class metrics
    for metric in ("precision", "recall", "f1"):
        fig = plot_per_class_metrics(metrics_by_model, metric=metric)
        fig.savefig(PLOTS / f"per_class_{metric}.png", dpi=150)
        plt.close(fig)

    # 5. Calibration
    fig = plot_calibration(test_labels, probabilities_by_model)
    fig.savefig(PLOTS / "calibration.png", dpi=150)
    plt.close(fig)

    # 6. Probability histograms
    for cls in CLASS_ORDER:
        fig = plot_probability_histogram(probabilities_by_model, cls)
        fig.savefig(PLOTS / f"probability_histogram_{cls}.png", dpi=150)
        plt.close(fig)

    # 7. PCA scree plot
    pca_reducer = PCAReducer.load(red_dir / "pca" / "reducer.joblib")
    fig = plot_pca_scree(pca_reducer)
    fig.savefig(PLOTS / "pca_scree.png", dpi=150)
    plt.close(fig)

    # 8. Feature importance (top genes by training variance)
    train_ids = json.loads((ROOT / "data" / "split_manifest.json").read_text(encoding="utf-8"))["partitions"]["train"]["sample_ids"]
    train_features = features.loc[train_ids]
    fig = plot_feature_importance(train_features, top_n=25)
    fig.savefig(PLOTS / "top_features_variance.png", dpi=150)
    plt.close(fig)

    # 9. MLP training history (best candidate by validation macro F1)
    mlp_metadata = json.loads(
        (ARTIFACTS / f"initial_{ARTIFACT_PREFIX}" / "mlp" / "metadata.json").read_text(encoding="utf-8")
    )
    best_candidate = max(mlp_metadata["candidates"], key=lambda c: c.get("validation_macro_f1", -1))
    history = best_candidate.get("history")
    if history:
        fig = plot_training_history(history, model_name="mlp")
        fig.savefig(PLOTS / "mlp_training_history.png", dpi=150)
        plt.close(fig)

    # 10. PCA component loadings (top contributing features to first components)
    loadings = pd.DataFrame(
        pca_reducer.pca_.components_,
        index=[f"PC{i+1}" for i in range(pca_reducer.pca_.n_components_)],
        columns=pca_reducer.input_columns_,
    )
    top_loadings = loadings.loc[["PC1", "PC2"]].abs().max(axis=0).sort_values(ascending=False).head(25)
    top_feature_names = top_loadings.index.tolist()
    importance_values = [
        float(v) for v in top_loadings.values if v is not None and str(v) != "nan"
    ]
    top_feature_names = [
        name for name, v in zip(top_feature_names, top_loadings.values)
        if v is not None and str(v) != "nan"
    ]
    fig, axis = plt.subplots(figsize=(8, max(4, 0.25 * len(top_feature_names))))
    axis.barh(list(range(len(top_feature_names))), importance_values, color="#9467bd", edgecolor="black", linewidth=0.5)
    axis.set_yticks(np.arange(len(top_feature_names)))
    axis.set_yticklabels(top_feature_names, fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("Max |loading| on PC1 or PC2")
    axis.set_title("Top features contributing to first PCA components (training set)")
    axis.grid(axis="x", linestyle=":", alpha=0.6)
    fig.tight_layout()
    fig.savefig(PLOTS / "pca_component_loadings.png", dpi=150)
    plt.close(fig)

    print("Figures written to", PLOTS)
    for path in sorted(PLOTS.glob("*.png")):
        print(" -", path.name)


if __name__ == "__main__":
    main()
