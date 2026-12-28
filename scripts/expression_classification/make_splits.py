"""Freeze the stratified train, validation and test sample IDs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from expression_classification.data import (  # noqa: E402
    recorded_checksums,
    duplicate_expression_profile_count,
    split_dataset,
    write_split_manifest,
)
from expression_classification.project import (  # noqa: E402
    load_config,
    load_expression,
    project_directory,
)


def main() -> None:
    project, _ = project_directory(__doc__)
    config = load_config(project)
    features, labels = load_expression(project, config)
    if duplicate_expression_profile_count(features):
        raise ValueError("Duplicate expression profiles must be resolved before splitting")

    fractions = tuple(config["split"]["fractions"])
    splits = split_dataset(
        features,
        labels,
        seed=config["split"]["seed"],
        train_fraction=fractions[0],
        validation_fraction=fractions[1],
        test_fraction=fractions[2],
    )
    # Write beside the target and rename only after the digest matches. Writing the manifest
    # first and checking afterwards made a mismatch destructive: Snakemake deletes the outputs
    # of a failed job, so the frozen, git-tracked manifest would be removed by the very check
    # meant to protect it.
    path = project / config["split"]["manifest"]
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + ".pending")
    try:
        digest = write_split_manifest(
            pending,
            splits,
            recorded_checksums(project / config["dataset"]["checksums"]),
            labels=labels,
            seed=config["split"]["seed"],
            fractions=fractions,
        )
        expected = config["frozen"]["manifest_sha256"]
        if digest != expected:
            raise ValueError(f"Split manifest SHA-256 changed: {digest} instead of {expected}")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    counts = {name: len(ids) for name, ids in splits.items()}
    print(f"{path.relative_to(project)}: {counts}, sha256 {digest}")


if __name__ == "__main__":
    main()
