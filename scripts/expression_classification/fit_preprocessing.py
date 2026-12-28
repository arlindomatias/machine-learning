"""Fit variance selection and standardization on the training partition only."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from expression_classification.preprocessing import FeaturePreprocessor  # noqa: E402
from expression_classification.project import (  # noqa: E402
    file_sha256,
    load_config,
    load_expression,
    partition,
    preprocessing_path,
    project_directory,
    read_manifest,
)


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    train_features, _ = partition(features, labels, manifest, "train")

    preprocessor = FeaturePreprocessor(n_features=config["preprocessing"]["n_features"])
    preprocessor.fit(train_features)
    # Written beside the target and renamed only after the digest matches, so a mismatch
    # cannot delete the frozen bundle. Snakemake removes the outputs of a failed job.
    path = preprocessing_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + ".pending")
    try:
        preprocessor.save(pending)
        digest = file_sha256(pending)
        expected = config["frozen"]["preprocessing_sha256"]
        if digest != expected:
            raise ValueError(f"Preprocessing SHA-256 changed: {digest} instead of {expected}")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    print(
        f"{path.relative_to(project)}: {len(preprocessor.selected_columns_)} features, "
        f"sha256 {digest}"
    )


if __name__ == "__main__":
    main()
