"""Repeat the released comparison on fresh stratified partitions."""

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
    write_json,
)
from expression_classification.stability import partition_stability, released_settings  # noqa: E402

_COLORS = {"logistic": "#1f77b4", "mlp": "#ff7f0e", "svm": "#2ca02c", "forest": "#d62728"}


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    settings = config["stability"]["partitions"]

    manifest_path = project / config["split"]["manifest"]
    manifest_digest = file_sha256(manifest_path)
    if manifest_digest != config["frozen"]["manifest_sha256"]:
        raise ValueError(f"{manifest_path.name}: digest does not match the frozen value")

    features, labels = load_expression(project, config)
    records = {
        stage: json.loads(
            (project / "reports" / f"{stage}_validation.json").read_text(encoding="utf-8")
        )
        for stage in ("initial", "extension", "reduction")
    }

    table = partition_stability(
        features,
        labels,
        count=settings["count"],
        seed_start=settings["seed_start"],
        split_fractions=config["split"]["fractions"],
        n_features=config["preprocessing"]["n_features"],
        models=settings["models"],
        settings=released_settings(records),
    )

    # The paired difference is what the released primary contrast could not estimate: on the
    # frozen partition logistic regression misses 2 of 121, so no paired test has room to
    # resolve anything. Over fresh partitions the difference has a distribution.
    wide = table.pivot(index="seed", columns="model", values="errors")
    differences = None
    if {"mlp", "logistic"} <= set(wide.columns):
        differences = (wide["mlp"] - wide["logistic"]).astype(int)

    output = project / "results" / "partition_stability.tsv"
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output, sep="\t", index=False)

    plots = project / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    # Counts, not curves. Thirty partitions have no order, and four lines over an axis that
    # only takes three values hide each other completely; the distribution is what matters.
    # <figure name="partition_stability">
    models = [name for name in _COLORS if name in set(table["model"])]
    n_partitions = table["partition"].nunique()
    levels = np.arange(int(table["errors"].max()) + 1)
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4), width_ratios=[3, 2])
    width = 0.8 / len(models)
    for index, name in enumerate(models):
        counts = [int((table.query("model == @name")["errors"] == value).sum())
                  for value in levels]
        offsets = levels + (index - (len(models) - 1) / 2) * width
        axes[0].bar(offsets, counts, width=width * 0.92, color=_COLORS[name],
                    edgecolor="black", linewidth=0.5, label=name)
        for position, count in zip(offsets, counts):
            if count:
                axes[0].text(position, count + 0.4, str(count), ha="center", fontsize=7)
    axes[0].set(
        xticks=levels, xlabel=f"Test errors of {int(table['test_samples'].median())}",
        ylabel=f"Partitions of {n_partitions}",
        title=f"{n_partitions} fresh splits, preprocessing refitted inside each",
    )
    axes[0].grid(axis="y", linestyle=":", alpha=0.6)
    axes[0].set_axisbelow(True)
    axes[0].set_ylim(0, n_partitions * 1.22)       # room for the labels and the legend
    axes[0].legend(title="Model", fontsize=8, ncol=len(models))

    if differences is not None:
        values = sorted(differences.unique())
        counts = [int((differences == value).sum()) for value in values]
        axes[1].bar(values, counts, width=0.6, color="#7f7f7f", edgecolor="black",
                    linewidth=0.5)
        for value, count in zip(values, counts):
            axes[1].text(value, count + 0.4, str(count), ha="center", fontsize=8)
        axes[1].axvline(0, color="black", linewidth=0.8)
        axes[1].set(
            xticks=values, xlabel="MLP errors minus logistic errors, same partition",
            ylabel=f"Partitions of {n_partitions}",
            title=f"Paired difference, mean {differences.mean():+.2f}",
        )
        axes[1].grid(axis="y", linestyle=":", alpha=0.6)
        axes[1].set_axisbelow(True)
        axes[1].set_ylim(0, max(counts) * 1.12)
    figure.tight_layout()
    figure.savefig(plots / "partition_stability.png", dpi=150)
    # </figure>
    plt.close(figure)

    payload = {
        "purpose": "repeated stratified partitions; the frozen partition is never replaced",
        "manifest_sha256": manifest_digest,
        "settings": settings,
        "hyperparameters": released_settings(records),
        "rows": table.to_dict(orient="records"),
    }
    if differences is not None:
        payload["mlp_minus_logistic_errors"] = {
            "values": differences.tolist(),
            "mean": float(differences.mean()),
            "partitions_mlp_better": int((differences < 0).sum()),
            "partitions_equal": int((differences == 0).sum()),
            "partitions_logistic_better": int((differences > 0).sum()),
        }
    digest = write_json(project / "reports" / "partition_stability.json", payload)

    summary = table.groupby("model")["errors"].agg(["min", "median", "max", "mean"])
    print(summary.to_string())
    if differences is not None:
        print(f"MLP minus logistic errors: mean {differences.mean():.3f}, "
              f"better in {(differences < 0).sum()}, equal in {(differences == 0).sum()}, "
              f"worse in {(differences > 0).sum()}")
    print(f"results/partition_stability.tsv: {len(table)} rows")
    print(f"reports/partition_stability.json: {digest}")


if __name__ == "__main__":
    main()
