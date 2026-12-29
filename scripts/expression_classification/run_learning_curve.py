"""Score the released models on smaller training sets and on fewer genes."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from expression_classification.project import (  # noqa: E402
    file_sha256,
    load_config,
    load_expression,
    project_directory,
    read_manifest,
    write_json,
)
from expression_classification.stability import learning_curve, released_settings  # noqa: E402

_COLORS = {"logistic": "#1f77b4", "mlp": "#ff7f0e", "svm": "#2ca02c", "forest": "#d62728"}


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    settings = config["stability"]["learning_curve"]

    manifest_path = project / config["split"]["manifest"]
    manifest_digest = file_sha256(manifest_path)
    if manifest_digest != config["frozen"]["manifest_sha256"]:
        raise ValueError(f"{manifest_path.name}: digest does not match the frozen value")

    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    records = {
        stage: json.loads(
            (project / "reports" / f"{stage}_validation.json").read_text(encoding="utf-8")
        )
        for stage in ("initial", "extension", "reduction")
    }

    table = learning_curve(
        features,
        labels,
        manifest,
        fractions=settings["training_fractions"],
        gene_counts=settings["gene_counts"],
        models=settings["models"],
        settings=released_settings(records),
        released_n_features=config["preprocessing"]["n_features"],
        subsample_seed=settings["subsample_seed"],
    )

    output = project / "results" / "learning_curve.tsv"
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output, sep="\t", index=False)

    plots = project / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    # <figure name="learning_curve">
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    panels = (
        ("training_fraction", "train_samples", "Training samples", axes[0]),
        ("n_genes", "n_features", "Genes kept by the selector", axes[1]),
    )
    for axis_name, x_column, x_label, axis in panels:
        subset = table[table["axis"] == axis_name]
        for model, rows in subset.groupby("model"):
            rows = rows.sort_values(x_column)
            axis.plot(rows[x_column].to_numpy(), rows["macro_f1"].to_numpy(), marker="o",
                      color=_COLORS.get(model), label=model)
        axis.set(xlabel=x_label, ylabel="Test macro F1", xscale="log")
        axis.grid(linestyle=":", alpha=0.6)
    axes[0].set_title(f"Training-set size, {int(table['n_features'].max()):,} genes")
    axes[1].set_title(f"Genes, {int(table['train_samples'].max())} training samples")
    axes[0].legend(title="Model", fontsize=8)
    # Both panels are zoomed far into the top of the scale, so the vertical distances look
    # larger than they are. This says what one test sample is worth on this axis.
    slope = abs(
        float(np.polyfit(table["errors"].to_numpy(), table["macro_f1"].to_numpy(), 1)[0])
    )
    figure.suptitle(
        "Released hyperparameters, preprocessing refitted in each regime, frozen test "
        f"partition. Axes are zoomed: one test error is worth about {slope:.3f} macro F1."
    )
    figure.tight_layout()
    figure.savefig(plots / "learning_curve.png", dpi=150)
    # </figure>
    plt.close(figure)

    digest = write_json(
        project / "reports" / "learning_curve.json",
        {
            "purpose": "performance against training-set size and gene count; descriptive",
            "manifest_sha256": manifest_digest,
            "settings": settings,
            "hyperparameters": released_settings(records),
            "rows": table.to_dict(orient="records"),
        },
    )
    print(table.to_string(index=False))
    print(f"results/learning_curve.tsv: {len(table)} rows")
    print(f"reports/learning_curve.json: {digest}")


if __name__ == "__main__":
    main()
