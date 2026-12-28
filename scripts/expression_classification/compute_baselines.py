"""Score the descriptive baselines on the frozen partitions and export the table."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from expression_classification.baselines import compute_baselines  # noqa: E402
from expression_classification.project import (  # noqa: E402
    file_sha256,
    load_config,
    load_expression,
    project_directory,
    read_manifest,
    write_json,
)


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    settings = config["baselines"]
    manifest_path = project / config["split"]["manifest"]
    digest = file_sha256(manifest_path)
    if digest != config["frozen"]["manifest_sha256"]:
        raise ValueError(f"{manifest_path.name}: digest does not match the frozen value")

    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    table = compute_baselines(
        features,
        labels,
        manifest,
        seed=settings["seed"],
        candidates=settings["one_gene_candidates"],
        leaves=settings["one_gene_leaves"],
        n_genes=settings["n_genes"],
        logistic_c=settings["logistic_c"],
    )

    output = project / "results" / "baseline_comparison.tsv"
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output, sep="\t", index=False)
    record = write_json(
        project / "reports" / "baselines.json",
        {
            "purpose": "descriptive baselines, scored after the test release; not candidates",
            "manifest_sha256": digest,
            "settings": settings,
            "baselines": table.to_dict(orient="records"),
        },
    )
    print(table.to_string(index=False))
    print(f"results/baseline_comparison.tsv: {len(table)} rows")
    print(f"reports/baselines.json: {record}")


if __name__ == "__main__":
    main()
