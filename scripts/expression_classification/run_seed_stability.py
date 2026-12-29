"""Refit the MLP and the autoencoder under several training seeds on the frozen partitions."""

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
    load_preprocessor,
    partition,
    preprocessing_path,
    project_directory,
    read_manifest,
    write_json,
)
from expression_classification.stability import released_settings, seed_stability  # noqa: E402


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    settings = config["stability"]["seed_stability"]

    manifest_path = project / config["split"]["manifest"]
    manifest_digest = file_sha256(manifest_path)
    bundle_digest = file_sha256(preprocessing_path(project))
    if manifest_digest != config["frozen"]["manifest_sha256"]:
        raise ValueError(f"{manifest_path.name}: digest does not match the frozen value")
    if bundle_digest != config["frozen"]["preprocessing_sha256"]:
        raise ValueError("preprocessing.joblib: digest does not match the frozen value")

    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    preprocessor = load_preprocessor(project)
    partitions = {
        name: partition(features, labels, manifest, name)
        for name in ("train", "validation", "test")
    }
    records = {
        stage: json.loads(
            (project / "reports" / f"{stage}_validation.json").read_text(encoding="utf-8")
        )
        for stage in ("initial", "extension", "reduction")
    }

    table = seed_stability(
        preprocessor.transform(partitions["train"][0]), partitions["train"][1],
        preprocessor.transform(partitions["validation"][0]), partitions["validation"][1],
        preprocessor.transform(partitions["test"][0]), partitions["test"][1],
        seeds=settings["seeds"],
        settings=released_settings(records),
        n_components=config["reduction"]["n_components"],
    )

    output = project / "results" / "seed_stability.tsv"
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output, sep="\t", index=False)

    plots = project / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    # Bars, not a line: the seeds have no order, so joining them would draw a trend that does
    # not exist. The counts are integers, so the ticks are too.
    # <figure name="seed_stability">
    released = int(table.loc[table["released"], "seed"].iloc[0])
    seeds = sorted(table["seed"].unique())
    positions = np.arange(len(seeds))
    figure, axis = plt.subplots(figsize=(8, 4.2))
    for offset, (name, colour) in zip((-0.2, 0.2), (("mlp", "#ff7f0e"),
                                                    ("autoencoder", "#8c564b"))):
        rows = table[table["model"] == name].set_index("seed").loc[seeds]
        counts = rows["errors"].to_numpy()
        axis.bar(positions + offset, counts, width=0.38, color=colour,
                 edgecolor="black", linewidth=0.5, label=name)
        # A zero-error seed draws no bar, so the count is written on every position: without
        # it an empty slot reads as a missing run instead of a perfect one.
        for position, count in zip(positions + offset, counts):
            axis.text(position, count + 0.08, str(int(count)), ha="center", fontsize=7)
    axis.set(
        xticks=positions,
        xticklabels=[f"{seed}*" if seed == released else str(seed) for seed in seeds],
        yticks=np.arange(0, int(table["errors"].max()) + 1),
        ylim=(0, int(table["errors"].max()) + 0.6),
        xlabel=f"Training seed (* {released} is the released run)",
        ylabel=f"Test errors of {int(table['test_samples'].iloc[0])}",
        title="Test errors by training seed, partitions and hyperparameters frozen",
    )
    axis.grid(axis="y", linestyle=":", alpha=0.6)
    axis.set_axisbelow(True)
    axis.legend(title="Pipeline", ncol=2, loc="upper left", fontsize=8)
    figure.tight_layout()
    figure.savefig(plots / "seed_stability.png", dpi=150)
    # </figure>
    plt.close(figure)

    digest = write_json(
        project / "reports" / "seed_stability.json",
        {
            "purpose": "training-seed variability of the two TensorFlow pipelines; descriptive",
            "manifest_sha256": manifest_digest,
            "preprocessing_sha256": bundle_digest,
            "settings": settings,
            "hyperparameters": released_settings(records),
            "rows": table.to_dict(orient="records"),
        },
    )
    print(table.to_string(index=False))
    print(f"results/seed_stability.tsv: {len(table)} rows")
    print(f"reports/seed_stability.json: {digest}")


if __name__ == "__main__":
    main()
