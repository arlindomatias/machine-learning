"""Labeled confusion matrix and model-analysis plots."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.decomposition import PCA
from sklearn.metrics import (
    auc,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    roc_curve,
)

from expression_classification.data import CLASS_ORDER

_COLORS = {
    "logistic": "#1f77b4",
    "mlp": "#ff7f0e",
    "svm": "#2ca02c",
    "forest": "#d62728",
    "pca": "#9467bd",
    "autoencoder": "#8c564b",
}


def plot_confusion_matrix(matrix: pd.DataFrame):
    """Return a figure displaying the five-class confusion matrix."""
    if not isinstance(matrix, pd.DataFrame) or matrix.index.tolist() != list(CLASS_ORDER) or matrix.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Confusion matrix must have CLASS_ORDER on both axes")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(5.5, 5))
    axis.imshow(matrix.to_numpy(), cmap="Blues")
    axis.set(
        xticks=np.arange(len(CLASS_ORDER)),
        yticks=np.arange(len(CLASS_ORDER)),
        xticklabels=CLASS_ORDER,
        yticklabels=CLASS_ORDER,
        xlabel="Predicted class",
        ylabel="True class",
    )
    for row in range(len(CLASS_ORDER)):
        for column in range(len(CLASS_ORDER)):
            axis.text(column, row, str(matrix.iat[row, column]), ha="center", va="center")
    figure.tight_layout()
    return figure


def plot_roc_curves(labels: pd.Series, probabilities_by_model: dict[str, pd.DataFrame]):
    """Return one-vs-rest ROC curves with AUC per class for several models."""
    import matplotlib.pyplot as plt

    if not probabilities_by_model:
        raise ValueError("probabilities_by_model must be nonempty")
    values = labels.to_numpy()
    encoded = np.array([list(CLASS_ORDER).index(name) for name in values])

    n_classes = len(CLASS_ORDER)
    ncols = min(3, n_classes)
    nrows = int(np.ceil(n_classes / ncols))
    figure, axes = plt.subplots(nrows, ncols, figsize=(4 * ncols, 3.5 * nrows), squeeze=False)
    axes = axes.flatten()

    for index, name in enumerate(CLASS_ORDER):
        axis = axes[index]
        axis.plot([0, 1], [0, 1], linestyle="--", color="gray", linewidth=1)
        for model_name, probabilities in probabilities_by_model.items():
            _validate_probabilities(labels, probabilities)
            scores = probabilities[name].to_numpy(dtype=np.float64)
            binary = (encoded == index).astype(int)
            fpr, tpr, _ = roc_curve(binary, scores)
            area = auc(fpr, tpr)
            axis.plot(
                fpr, tpr, label=f"{model_name} (AUC={area:.3f})",
                color=_COLORS.get(model_name),
                linewidth=1.5,
            )
        axis.set_xlabel("False positive rate")
        axis.set_ylabel("True positive rate")
        axis.set_title(f"{name} one-vs-rest ROC")
        axis.legend(fontsize=7, loc="lower right")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
    for spare in range(index + 1, len(axes)):
        axes[spare].set_visible(False)
    figure.suptitle("One-vs-rest ROC curves by class", fontsize=12)
    figure.tight_layout(rect=(0, 0.03, 1, 0.97))
    return figure


def plot_precision_recall_curves(labels: pd.Series, probabilities_by_model: dict[str, pd.DataFrame]):
    """Return precision-recall curves with average precision per class."""
    import matplotlib.pyplot as plt

    if not probabilities_by_model:
        raise ValueError("probabilities_by_model must be nonempty")
    values = labels.to_numpy()
    encoded = np.array([list(CLASS_ORDER).index(name) for name in values])

    n_classes = len(CLASS_ORDER)
    ncols = min(3, n_classes)
    nrows = int(np.ceil(n_classes / ncols))
    figure, axes = plt.subplots(nrows, ncols, figsize=(4 * ncols, 3.5 * nrows), squeeze=False)
    axes = axes.flatten()

    for index, name in enumerate(CLASS_ORDER):
        axis = axes[index]
        axis.set_xlabel("Recall")
        axis.set_ylabel("Precision")
        axis.set_title(f"{name} precision-recall")
        for model_name, probabilities in probabilities_by_model.items():
            _validate_probabilities(labels, probabilities)
            scores = probabilities[name].to_numpy(dtype=np.float64)
            binary = (encoded == index).astype(int)
            precision, recall, _ = precision_recall_curve(binary, scores)
            ap = average_precision_score(binary, scores)
            axis.plot(
                recall, precision, label=f"{model_name} (AP={ap:.3f})",
                color=_COLORS.get(model_name),
                linewidth=1.5,
            )
        axis.legend(fontsize=7, loc="lower left")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
    for spare in range(index + 1, len(axes)):
        axes[spare].set_visible(False)
    figure.suptitle("Precision-recall curves by class", fontsize=12)
    figure.tight_layout(rect=(0, 0.03, 1, 0.97))
    return figure


def plot_training_history(history: dict[str, list[float]], model_name: str = "mlp"):
    """Return training and validation loss curves by epoch."""
    import matplotlib.pyplot as plt

    if "loss" not in history:
        raise ValueError("history must contain a 'loss' series")
    epochs = np.arange(1, len(history["loss"]) + 1)
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.plot(epochs, history["loss"], label="training loss", color=_COLORS.get(model_name, "#1f77b4"), linewidth=1.5)
    if "val_loss" in history:
        axis.plot(epochs, history["val_loss"], label="validation loss", linestyle="--", color="#7f7f7f", linewidth=1.5)
        best_epoch = int(np.argmin(history["val_loss"])) + 1
        axis.axvline(best_epoch, color="#7f7f7f", linestyle=":", linewidth=1)
        axis.annotate(
            f"best epoch {best_epoch}",
            xy=(best_epoch, history["val_loss"][best_epoch - 1]),
            xytext=(best_epoch, max(history["val_loss"])),
            arrowprops=dict(arrowstyle="->", color="#7f7f7f", lw=0.8),
            fontsize=8,
            ha="center",
        )
    axis.set_xlabel("Epoch")
    axis.set_ylabel("Loss")
    axis.set_title(f"{model_name.upper()} training history")
    axis.legend(fontsize=9)
    figure.tight_layout()
    return figure


def plot_model_comparison(metrics_by_model: dict[str, dict]):
    """Return grouped bar chart of macro F1 and accuracy across models."""
    import matplotlib.pyplot as plt

    if not metrics_by_model:
        raise ValueError("metrics_by_model must be nonempty")
    model_names = list(metrics_by_model)
    macro_f1 = [metrics_by_model[name]["macro_f1"] for name in model_names]
    accuracy = [metrics_by_model[name]["accuracy"] for name in model_names]

    x = np.arange(len(model_names))
    width = 0.38
    figure, axis = plt.subplots(figsize=(7, 4.5))
    bars1 = axis.bar(x - width / 2, macro_f1, width, label="Macro F1", color="#4c78a8", edgecolor="black", linewidth=0.5)
    bars2 = axis.bar(x + width / 2, accuracy, width, label="Accuracy", color="#f58518", edgecolor="black", linewidth=0.5)
    axis.set_xticks(x)
    axis.set_xticklabels(model_names, rotation=15, ha="right")
    axis.set_ylabel("Score")
    axis.set_ylim(0, 1.05)
    axis.set_title("Model comparison on frozen test set")
    axis.legend(fontsize=9)
    axis.grid(axis="y", linestyle=":", alpha=0.6)
    for bars in (bars1, bars2):
        for bar in bars:
            height = bar.get_height()
            axis.annotate(f"{height:.3f}", (bar.get_x() + bar.get_width() / 2, height),
                          textcoords="offset points", xytext=(0, 3), ha="center", fontsize=7)
    figure.tight_layout()
    return figure


def plot_per_class_metrics(metrics_by_model: dict[str, dict], metric: str = "f1"):
    """Return grouped bar chart of a per-class metric side by side by model."""
    import matplotlib.pyplot as plt

    if metric not in {"precision", "recall", "f1"}:
        raise ValueError("metric must be precision, recall, or f1")
    if not metrics_by_model:
        raise ValueError("metrics_by_model must be nonempty")

    model_names = list(metrics_by_model)
    classes = list(CLASS_ORDER)
    values = np.array([[metrics_by_model[m]["per_class"][c][metric] for c in classes] for m in model_names])

    x = np.arange(len(classes))
    width = 0.8 / max(len(model_names), 1)
    figure, axis = plt.subplots(figsize=(7, 4.5))
    for i, model_name in enumerate(model_names):
        axis.bar(x + (i - len(model_names) / 2) * width + width / 2, values[i], width,
                 label=model_name, color=_COLORS.get(model_name), edgecolor="black", linewidth=0.5)
    axis.set_xticks(x)
    axis.set_xticklabels(classes)
    axis.set_ylabel(metric.capitalize())
    axis.set_ylim(0, 1.05)
    axis.set_title(f"{metric.capitalize()} by class and model")
    axis.legend(fontsize=8, ncol=len(model_names), loc="lower center", bbox_to_anchor=(0.5, -0.22))
    axis.grid(axis="y", linestyle=":", alpha=0.6)
    figure.tight_layout()
    return figure


def plot_calibration(labels: pd.Series, probabilities_by_model: dict[str, pd.DataFrame], n_bins: int = 10):
    """Return reliability diagrams (calibration curves) per class."""
    import matplotlib.pyplot as plt

    if not probabilities_by_model:
        raise ValueError("probabilities_by_model must be nonempty")
    values = labels.to_numpy()
    encoded = np.array([list(CLASS_ORDER).index(name) for name in values])

    n_classes = len(CLASS_ORDER)
    ncols = min(3, n_classes)
    nrows = int(np.ceil(n_classes / ncols))
    figure, axes = plt.subplots(nrows, ncols, figsize=(4 * ncols, 3.5 * nrows), squeeze=False)
    axes = axes.flatten()

    for index, name in enumerate(CLASS_ORDER):
        axis = axes[index]
        axis.plot([0, 1], [0, 1], linestyle="--", color="gray", linewidth=1)
        axis.set_xlabel("Mean predicted probability")
        axis.set_ylabel("Fraction of positives")
        axis.set_title(f"{name} calibration")
        for model_name, probabilities in probabilities_by_model.items():
            _validate_probabilities(labels, probabilities)
            scores = probabilities[name].to_numpy(dtype=np.float64)
            binary = (encoded == index).astype(int)
            fraction_of_positives, mean_predicted_value = calibration_curve(
                binary, scores, n_bins=n_bins, strategy="uniform"
            )
            axis.plot(
                mean_predicted_value, fraction_of_positives, marker="o", markersize=4,
                label=model_name, color=_COLORS.get(model_name), linewidth=1.5,
            )
        axis.legend(fontsize=7, loc="lower right")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
    for spare in range(index + 1, len(axes)):
        axes[spare].set_visible(False)
    figure.suptitle("Calibration (reliability) diagrams by class", fontsize=12)
    figure.tight_layout(rect=(0, 0.03, 1, 0.97))
    return figure


def plot_probability_histogram(probabilities_by_model: dict[str, pd.DataFrame], class_name: str):
    """Return histogram of predicted probabilities for one class across models."""
    import matplotlib.pyplot as plt

    if class_name not in CLASS_ORDER:
        raise ValueError(f"class_name must be one of {CLASS_ORDER}")
    if not probabilities_by_model:
        raise ValueError("probabilities_by_model must be nonempty")

    figure, axis = plt.subplots(figsize=(6, 4))
    for model_name, probabilities in probabilities_by_model.items():
        if probabilities.columns.tolist() != list(CLASS_ORDER):
            raise ValueError("Probability columns must match CLASS_ORDER exactly")
        scores = probabilities[class_name].to_numpy(dtype=np.float64)
        if not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
            raise ValueError("Probabilities must be finite within [0, 1]")
        axis.hist(scores, bins=20, range=(0, 1), alpha=0.6, label=model_name,
                  color=_COLORS.get(model_name), edgecolor="black", linewidth=0.5)
    axis.set_xlabel(f"Predicted probability of {class_name}")
    axis.set_ylabel("Sample count")
    axis.set_title(f"Predicted-probability histogram for {class_name}")
    axis.legend(fontsize=8)
    axis.grid(axis="y", linestyle=":", alpha=0.6)
    figure.tight_layout()
    return figure


def plot_pca_scree(reducer) -> object:
    """Return scree plot of PCA explained variance ratio."""
    import matplotlib.pyplot as plt

    if not hasattr(reducer, "pca_"):
        raise ValueError("Reducer must be a fitted PCAReducer")
    explained = reducer.pca_.explained_variance_ratio_
    cumulative = np.cumsum(explained)
    components = np.arange(1, len(explained) + 1)
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.bar(components, explained, color="#4c78a8", edgecolor="black", linewidth=0.5, label="Individual variance")
    axis.plot(components, cumulative, marker="o", color="#d62728", linewidth=1.5, label="Cumulative variance")
    axis.set_xlabel("Principal component")
    axis.set_ylabel("Explained variance ratio")
    axis.set_title("PCA scree plot (training set)")
    axis.set_xticks(components[:: max(1, len(components) // 10)])
    axis.legend(fontsize=8)
    axis.grid(axis="y", linestyle=":", alpha=0.6)
    figure.tight_layout()
    return figure


def plot_feature_importance(features: pd.DataFrame, top_n: int = 25):
    """Return bar chart of the top features by training-set variance."""
    import matplotlib.pyplot as plt

    if not isinstance(features, pd.DataFrame) or features.empty:
        raise ValueError("features must be a nonempty DataFrame")
    variances = features.var(axis=0, ddof=0).sort_values(ascending=False)
    top = variances.head(top_n)
    figure, axis = plt.subplots(figsize=(8, max(4, 0.25 * len(top))))
    axis.barh(np.arange(len(top)), top.values, color="#4c78a8", edgecolor="black", linewidth=0.5)
    axis.set_yticks(np.arange(len(top)))
    axis.set_yticklabels(top.index.tolist(), fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("Variance (training set)")
    axis.set_title(f"Top {top_n} features by training-set variance")
    axis.grid(axis="x", linestyle=":", alpha=0.6)
    figure.tight_layout()
    return figure


def plot_learning_curve(
    train_features: pd.DataFrame,
    train_labels: pd.Series,
    validation_features: pd.DataFrame,
    validation_labels: pd.Series,
    *,
    fractions: tuple[float, ...] = (0.25, 0.5, 0.75, 1.0),
    seed: int = 42,
) -> object:
    """Return macro-F1 vs training-set size curve for logistic regression."""
    import matplotlib.pyplot as plt
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import f1_score

    if not isinstance(train_features, pd.DataFrame) or not isinstance(train_labels, pd.Series):
        raise ValueError("Training features and labels are required")
    if not train_features.index.equals(train_labels.index):
        raise ValueError("Training features and labels must be aligned")
    n_total = len(train_features)
    sizes = []
    scores = []
    rng = np.random.default_rng(seed)
    for fraction in fractions:
        n = max(10, int(n_total * fraction))
        positions = rng.choice(n_total, size=n, replace=False)
        subset_x = train_features.iloc[positions]
        subset_y = train_labels.iloc[positions]
        model = LogisticRegression(C=0.01, penalty="l2", solver="lbfgs", max_iter=2000, random_state=42)
        model.fit(subset_x, subset_y)
        predicted = model.predict(validation_features)
        score = float(f1_score(validation_labels, predicted, labels=list(range(len(CLASS_ORDER))), average="macro", zero_division=0))
        sizes.append(n)
        scores.append(score)
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.plot(sizes, scores, marker="o", color="#1f77b4", linewidth=1.5)
    axis.set_xlabel("Training-set size")
    axis.set_ylabel("Validation macro F1")
    axis.set_title("Learning curve (logistic regression, frozen validation)")
    axis.grid(axis="both", linestyle=":", alpha=0.6)
    figure.tight_layout()
    return figure


def _validate_probabilities(labels: pd.Series, probabilities: pd.DataFrame) -> None:
    if labels.index.has_duplicates or probabilities.index.has_duplicates:
        raise ValueError("Sample IDs must be unique")
    if not labels.index.equals(probabilities.index):
        raise ValueError("Labels and probabilities must have identical sample ID order")
    if probabilities.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Probability columns must match CLASS_ORDER exactly")
    values = probabilities.to_numpy(dtype=np.float64)
    if not np.isfinite(values).all() or (values < 0).any() or (values > 1).any():
        raise ValueError("Probabilities must be finite within [0, 1]")
    if not np.allclose(values.sum(axis=1), 1, atol=1e-6, rtol=0):
        raise ValueError("Probability rows must sum to 1 within 1e-6")
