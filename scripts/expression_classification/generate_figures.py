"""Generate the model-analysis figures from the frozen artifacts and test metrics."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from expression_classification.figures import (  # noqa: E402
    plot_calibration,
    plot_confusion_matrix,
    plot_feature_importance,
    plot_model_comparison,
    plot_pca_scree,
    plot_per_class_metrics,
    plot_precision_recall_curves,
    plot_probability_histogram,
    plot_roc_curves,
    plot_training_history,
)
from expression_classification.predict import STAGE_MODELS, all_probabilities  # noqa: E402
from expression_classification.preprocessing import PCAReducer  # noqa: E402
from expression_classification.project import (  # noqa: E402
    load_config,
    load_expression,
    load_preprocessor,
    partition,
    project_directory,
    read_manifest,
)


def _test_metrics(project: Path) -> dict:
    """Collect the released test metrics of every stage, in model order."""
    metrics = {}
    for stage in STAGE_MODELS:
        record = json.loads(
            (project / "reports" / f"{stage}_test_metrics.json").read_text(encoding="utf-8")
        )
        metrics.update(record["metrics"])
    return metrics


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    plots = project / "plots"
    plots.mkdir(parents=True, exist_ok=True)

    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    preprocessor = load_preprocessor(project)
    test_features, test_labels = partition(features, labels, manifest, "test")
    test_x = preprocessor.transform(test_features)
    train_features, _ = partition(features, labels, manifest, "train")

    probabilities = all_probabilities(project, test_x)
    metrics = _test_metrics(project)
    classes = list(config["dataset"]["classes"])

    for name, scored in metrics.items():
        # <figure name="logistic_confusion">
        matrix = pd.DataFrame(
            scored["confusion_matrix"],
            index=pd.Index(classes, name="true"),
            columns=pd.Index(classes, name="predicted"),
        )
        figure = plot_confusion_matrix(matrix, model_name=name)
        figure.savefig(plots / f"{name}_confusion.png", dpi=150)
        # </figure>
        plt.close(figure)

    # <figure name="roc_curves">
    figure = plot_roc_curves(test_labels, probabilities)
    figure.savefig(plots / "roc_curves.png", dpi=150)
    # </figure>
    plt.close(figure)

    # <figure name="precision_recall_curves">
    figure = plot_precision_recall_curves(test_labels, probabilities)
    figure.savefig(plots / "precision_recall_curves.png", dpi=150)
    # </figure>
    plt.close(figure)

    # <figure name="model_comparison">
    figure = plot_model_comparison(metrics)
    figure.savefig(plots / "model_comparison.png", dpi=150)
    # </figure>
    plt.close(figure)

    for metric in ("precision", "recall", "f1"):
        # <figure name="per_class_f1">
        figure = plot_per_class_metrics(metrics, metric=metric)
        figure.savefig(plots / f"per_class_{metric}.png", dpi=150)
        # </figure>
        plt.close(figure)

    # <figure name="calibration">
    figure = plot_calibration(test_labels, probabilities)
    figure.savefig(plots / "calibration.png", dpi=150)
    # </figure>
    plt.close(figure)

    for name in config["dataset"]["classes"]:
        # <figure name="probability_histogram_BRCA">
        figure = plot_probability_histogram(probabilities, name)
        figure.savefig(plots / f"probability_histogram_{name}.png", dpi=150)
        # </figure>
        plt.close(figure)

    reducer = PCAReducer.load(project / "artifacts" / "reduction" / "pca" / "reducer.joblib")
    # <figure name="pca_scree">
    figure = plot_pca_scree(reducer)
    figure.savefig(plots / "pca_scree.png", dpi=150)
    # </figure>
    plt.close(figure)

    # <figure name="top_features_variance">
    figure = plot_feature_importance(train_features, top_n=25)
    figure.savefig(plots / "top_features_variance.png", dpi=150)
    # </figure>
    plt.close(figure)

    metadata = json.loads(
        (project / "artifacts" / "initial" / "mlp" / "metadata.json").read_text(encoding="utf-8")
    )
    best = max(metadata["candidates"], key=lambda item: item.get("validation_macro_f1", -1))
    # <figure name="mlp_training_history">
    figure = plot_training_history(best["history"], model_name="mlp")
    figure.savefig(plots / "mlp_training_history.png", dpi=150)
    # </figure>
    plt.close(figure)

    # <figure name="pca_component_loadings">
    loadings = pd.DataFrame(
        reducer.pca_.components_,
        index=[f"PC{number + 1}" for number in range(reducer.pca_.n_components_)],
        columns=reducer.input_columns_,
    )
    top = loadings.loc[["PC1", "PC2"]].abs().max(axis=0).sort_values(ascending=False).head(25)
    figure, axis = plt.subplots(figsize=(8, max(4, 0.25 * len(top))))
    axis.barh(np.arange(len(top)), top.to_numpy(), color="#9467bd", edgecolor="black", linewidth=0.5)
    axis.set_yticks(np.arange(len(top)))
    axis.set_yticklabels(top.index.tolist(), fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("Max |loading| on PC1 or PC2")
    axis.set_title("Top features contributing to first PCA components (training set)")
    axis.grid(axis="x", linestyle=":", alpha=0.6)
    figure.tight_layout()
    figure.savefig(plots / "pca_component_loadings.png", dpi=150)
    # </figure>
    plt.close(figure)

    print(f"Figures written to {plots.relative_to(project)}")
    for path in sorted(plots.glob("*.png")):
        print(" -", path.name)


if __name__ == "__main__":
    main()
