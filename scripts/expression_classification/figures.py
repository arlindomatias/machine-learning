"""Labeled confusion matrix and model-analysis plots."""

from __future__ import annotations

import numpy as np
import pandas as pd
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


def plot_confusion_matrix(matrix: pd.DataFrame, model_name: str | None = None):
    """Return a figure displaying the five-class confusion matrix.

    The row labels carry the class size, because the colour encodes raw counts and therefore
    mostly shows how many samples each class has. Cell text switches to white on the dark end
    of the colour map, where black was unreadable.
    """
    if not isinstance(matrix, pd.DataFrame) or matrix.index.tolist() != list(CLASS_ORDER) or matrix.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Confusion matrix must have CLASS_ORDER on both axes")
    import matplotlib.pyplot as plt

    counts = matrix.to_numpy()
    row_totals = counts.sum(axis=1)
    figure, axis = plt.subplots(figsize=(5.8, 5.2))
    image = axis.imshow(counts, cmap="Blues")
    axis.set(
        xticks=np.arange(len(CLASS_ORDER)),
        yticks=np.arange(len(CLASS_ORDER)),
        xticklabels=CLASS_ORDER,
        yticklabels=[f"{name} (n={total})" for name, total in zip(CLASS_ORDER, row_totals)],
        xlabel="Predicted class",
        ylabel="True class",
    )
    title = "Confusion matrix" if model_name is None else f"{model_name}: confusion matrix"
    axis.set_title(f"{title}, {int(counts.sum())} test samples")
    threshold = counts.max() / 2 if counts.max() else 0
    for row in range(len(CLASS_ORDER)):
        for column in range(len(CLASS_ORDER)):
            value = counts[row, column]
            axis.text(column, row, str(value), ha="center", va="center",
                      color="white" if value > threshold else "black")
    figure.colorbar(image, ax=axis, shrink=0.8, label="Samples")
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
        # The annotation goes above the axes, not at the maximum validation loss, where its own
        # line used to cross it.
        axis.annotate(
            f"best epoch {best_epoch}",
            xy=(best_epoch, history["val_loss"][best_epoch - 1]),
            xytext=(best_epoch, 0.94), textcoords=("data", "axes fraction"),
            arrowprops=dict(arrowstyle="->", color="#7f7f7f", lw=0.8),
            fontsize=8,
            ha="center",
        )
    # The losses span four orders of magnitude, from 0.37 to 1.6e-05. On a linear axis the
    # first epoch sets the scale and everything after it lies flat on zero, so the selected
    # epoch cannot be seen.
    axis.set_yscale("log")
    axis.set_xlabel("Epoch")
    axis.set_ylabel("Loss (log scale)")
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
    """Return reliability diagrams per class, as unconnected points sized by bin support.

    Lines are deliberately absent. With 121 test samples in 10 uniform bins most bins hold one
    or two samples, and joining their points across empty bins drew structure the data cannot
    support. Marker area is proportional to the number of samples in the bin, so a point built
    on one sample is visibly not a point built on a hundred.
    """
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
    edges = np.linspace(0, 1, n_bins + 1)
    area_per_sample = 12.0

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
            assigned = np.clip(np.digitize(scores, edges[1:-1], right=False), 0, n_bins - 1)
            means, fractions, supports = [], [], []
            for bin_index in range(n_bins):
                selected = assigned == bin_index
                if not selected.any():
                    continue
                means.append(scores[selected].mean())
                fractions.append(binary[selected].mean())
                supports.append(int(selected.sum()))
            axis.scatter(
                means, fractions, s=[area_per_sample * count for count in supports],
                label=model_name, color=_COLORS.get(model_name), alpha=0.65,
                edgecolor="black", linewidth=0.4,
            )
        # Proxy handles at a fixed size: a scatter legend copies the marker area, and the
        # largest bins would fill the panel.
        axis.legend(
            handles=[
                plt.Line2D([], [], marker="o", linestyle="none", markersize=5,
                           markerfacecolor=_COLORS.get(model_name), markeredgecolor="black",
                           markeredgewidth=0.4, label=model_name)
                for model_name in probabilities_by_model
            ],
            fontsize=7, loc="lower right",
        )
        axis.set_xlim(-0.02, 1.02)
        axis.set_ylim(-0.02, 1.02)
    for spare in range(index + 1, len(axes)):
        axes[spare].set_visible(False)
    size_handles = [
        plt.scatter([], [], s=area_per_sample * count, color="gray", alpha=0.65,
                    edgecolor="black", linewidth=0.4, label=f"{count} sample"
                    + ("" if count == 1 else "s"))
        for count in (1, 10, 50)
    ]
    figure.legend(handles=size_handles, title="Samples in bin", loc="lower right",
                  bbox_to_anchor=(0.98, 0.06), fontsize=8, title_fontsize=8,
                  labelspacing=1.4, borderpad=1.0, frameon=True)
    figure.suptitle(
        f"Calibration (reliability) diagrams by class\n"
        f"{n_bins} uniform bins over {len(labels)} test samples; marker area is bin support, "
        f"and points are not joined",
        fontsize=11,
    )
    figure.tight_layout(rect=(0, 0.03, 1, 0.94))
    return figure


def plot_probability_histogram(probabilities_by_model: dict[str, pd.DataFrame], class_name: str):
    """Return one histogram panel per model of the predicted probabilities for one class.

    The models had been drawn filled on one pair of axes, where each model covered the ones
    before it: logistic regression, the baseline of the confirmatory comparison, was invisible
    in every class, and the overlaps produced colours that no legend explained. One panel per
    model shows all of them. The count axis is logarithmic because almost every sample falls in
    the first or the last bin, which on a linear axis flattens everything between them.
    """
    import matplotlib.pyplot as plt

    if class_name not in CLASS_ORDER:
        raise ValueError(f"class_name must be one of {CLASS_ORDER}")
    if not probabilities_by_model:
        raise ValueError("probabilities_by_model must be nonempty")

    model_names = list(probabilities_by_model)
    ncols = min(3, len(model_names))
    nrows = int(np.ceil(len(model_names) / ncols))
    figure, axes = plt.subplots(nrows, ncols, figsize=(3.4 * ncols, 2.8 * nrows),
                                squeeze=False, sharex=True, sharey=True)
    axes = axes.flatten()
    for index, model_name in enumerate(model_names):
        probabilities = probabilities_by_model[model_name]
        if probabilities.columns.tolist() != list(CLASS_ORDER):
            raise ValueError("Probability columns must match CLASS_ORDER exactly")
        scores = probabilities[class_name].to_numpy(dtype=np.float64)
        if not np.isfinite(scores).all() or (scores < 0).any() or (scores > 1).any():
            raise ValueError("Probabilities must be finite within [0, 1]")
        axis = axes[index]
        axis.hist(scores, bins=20, range=(0, 1), color=_COLORS.get(model_name),
                  edgecolor="black", linewidth=0.5)
        axis.set_yscale("log")
        axis.set_title(model_name, fontsize=10)
        axis.grid(axis="y", linestyle=":", alpha=0.6)
        if index % ncols == 0:
            axis.set_ylabel("Sample count (log)")
        if index >= len(model_names) - ncols:
            axis.set_xlabel(f"Predicted probability of {class_name}")
    for spare in range(len(model_names), len(axes)):
        axes[spare].set_visible(False)
    figure.suptitle(
        f"Predicted-probability histograms for {class_name}, 20 bins, one panel per model",
        fontsize=11,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.95))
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
