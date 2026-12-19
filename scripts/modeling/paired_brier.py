"""Paired, fold-stratified cluster bootstrap of fixed scaffold-CV OOF losses.

Percentile intervals are exploratory and conditional on the development folds
and predictions. They do not capture refitting variability or dependence from
shared training sets or studies, and are not simultaneous confidence intervals.
"""

import hashlib
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT_FIELDS = ("reference", "candidate", "delta_brier", "ci_lower", "ci_upper", "n_groups", "n_rows")


def read_development(source):
    types = {"row_index": int, "structure_id": str, "y": int, "scaffold_fold": int}
    rows = pd.read_csv(source, sep="\t", usecols=types.keys(), dtype=types, keep_default_na=False)
    rows = rows.sort_values("row_index").set_index("structure_id", verify_integrity=True)
    if ((rows.index.str.strip() == "").any() or not rows["row_index"].is_unique
            or (rows["row_index"] < 0).any() or set(rows["y"]) != {0, 1}
            or set(rows["scaffold_fold"]) != set(range(5))):
        raise ValueError("Invalid structure IDs, offsets, labels or scaffold folds in development manifest")
    return rows


def read_probabilities(source, development):
    types = {"structure_id": str, "fold": int, "y": int, "probability": float}
    rows = pd.read_csv(source, sep="\t", dtype=types, keep_default_na=False)
    if set(rows.columns) != types.keys():
        raise ValueError(f"Invalid OOF schema: {source}")
    rows = rows.set_index("structure_id", verify_integrity=True)
    if len(rows) != len(development) or not development.index.isin(rows.index).all():
        raise ValueError(f"OOF structures differ from frozen development membership: {source}")
    rows = rows.loc[development.index]
    if (not np.array_equal(rows["y"], development["y"])
            or not np.array_equal(rows["fold"], development["scaffold_fold"])):
        raise ValueError(f"OOF labels or folds differ from the scaffold manifest: {source}")
    probability = rows["probability"].to_numpy()
    if not np.isfinite(probability).all() or np.any((probability < 0) | (probability > 1)):
        raise ValueError(f"Invalid OOF probabilities: {source}")
    return probability


def scaffold_components(development, index, matrices):
    """Recreate the split generator's union on the surviving development rows."""
    index = index.set_index("structure_id", verify_integrity=True)
    if not np.array_equal(np.sort(index["row_index"]), np.arange(len(index))):
        raise ValueError("Feature index is not a bijection between structure IDs and matrix offsets")
    if not development.index.isin(index.index).all():
        raise ValueError("Missing development structure in feature index")
    rows = index.loc[development.index]
    offsets = development["row_index"].to_numpy()
    if (not np.array_equal(rows["row_index"], offsets)
            or rows["related_form_group_id"].str.strip().eq("").any()):
        raise ValueError("Invalid development offsets or missing related-form groups in feature index")

    relations = [rows["related_form_group_id"], rows["scaffold_id"]]
    for matrix in matrices:
        if (matrix.ndim != 2 or matrix.shape[0] != len(index) or matrix.shape[1] == 0
                or matrix.dtype.kind not in "iuf"):
            raise ValueError("Invalid feature matrix for scaffold component reconstruction")
        vectors = matrix[offsets]
        if not np.isfinite(vectors).all():
            raise ValueError("Nonfinite development feature values")
        _, equivalence = np.unique(vectors, axis=0, return_inverse=True)
        relations.append(equivalence)

    # Same connected-component rule as make_splits.py, which requires a Snakemake
    # object at import time. Restricting to development preserves its components:
    # the approved holdout was split on whole components of the same union.
    parent = list(range(len(rows)))

    def root(row):
        while row != parent[row]:
            parent[row] = parent[parent[row]]
            row = parent[row]
        return row

    for relation in relations:
        first = {}
        for row, value in enumerate(relation):
            if value == "":
                continue  # Empty Murcko scaffolds do not connect structures.
            left, right = sorted((root(row), root(first.setdefault(value, row))))
            parent[right] = left
    return np.unique([root(row) for row in range(len(rows))], return_inverse=True)[1]


def bootstrap_differences(differences, components, folds, seed, replicates, confidence):
    group_sizes = np.bincount(components)
    group_folds = np.empty(len(group_sizes), dtype=folds.dtype)
    group_folds[components] = folds
    if not np.array_equal(group_folds[components], folds):
        raise ValueError("A reconstructed scaffold component spans multiple CV folds")

    group_sums = np.zeros((len(group_sizes), differences.shape[1]))
    np.add.at(group_sums, components, differences)
    rng = np.random.default_rng(seed)
    totals = np.zeros((replicates, differences.shape[1]))
    row_counts = np.zeros(replicates, dtype=int)
    for fold in np.unique(folds):
        eligible = np.flatnonzero(group_folds == fold)
        draws = rng.choice(eligible, size=(replicates, len(eligible)), replace=True)
        row_counts += group_sizes[draws].sum(axis=1)
        for column in range(differences.shape[1]):
            totals[:, column] += group_sums[draws, column].sum(axis=1)
    tail = (1 - confidence) / 2
    limits = np.quantile(totals / row_counts[:, None], (tail, 1 - tail), axis=0)
    return differences.mean(axis=0), limits


def check_frozen(inputs, params):
    expected = params.frozen
    files = [(key, getattr(inputs, key), expected[key]) for key in ("development", "index")]
    for kind, names in (("matrices", params.representations), ("predictions", params.candidates)):
        if set(names) != set(expected[kind]) or len(names) != len(expected[kind]):
            raise ValueError(f"Frozen {kind} names do not match")
        for name, path in zip(names, getattr(inputs, kind), strict=True):
            files.append((name, path, expected[kind][name]))
    for name, path, digest in files:
        with Path(path).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Frozen input mismatch: {name} ({path})")


def run(workflow):
    params = workflow.params
    check_frozen(workflow.input, params)
    labels = list(params.candidates)
    predictions = list(workflow.input.predictions)
    matrices = list(workflow.input.matrices)
    replicates = getattr(params, "replicates", 5000)
    confidence = getattr(params, "confidence", 0.95)
    if (len(labels) != len(predictions) or len(set(labels)) != len(labels) or len(labels) < 2
            or params.reference not in labels
            or sum(label.split("_", 1)[0] == "prior" for label in labels) != 1
            or len({Path(path).resolve() for path in predictions}) != len(labels)):
        raise ValueError("Supply one OOF file per unique label, including the reference and exactly one prior")
    if len(matrices) != 4 or len({Path(path).resolve() for path in matrices}) != 4:
        raise ValueError("Expected four distinct frozen feature matrices (FS01, FS04, FS05, FS07)")
    if replicates < 2 or not 0 < confidence < 1:
        raise ValueError("Require at least two replicates and a confidence level strictly between 0 and 1")

    development = read_development(workflow.input.development)
    index_types = {"structure_id": str, "row_index": int, "related_form_group_id": str, "scaffold_id": str}
    index = pd.read_csv(workflow.input.index, sep="\t", usecols=index_types.keys(), dtype=index_types,
                        keep_default_na=False)
    components = scaffold_components(
        development, index, (np.load(path, mmap_mode="r", allow_pickle=False) for path in matrices),
    )
    probabilities = {label: read_probabilities(path, development)
                     for label, path in zip(labels, predictions, strict=True)}
    y = development["y"].to_numpy()
    reference_loss = (probabilities.pop(params.reference) - y) ** 2
    candidate_loss = (np.column_stack(list(probabilities.values())) - y[:, None]) ** 2
    point, (lower, upper) = bootstrap_differences(
        candidate_loss - reference_loss[:, None], components, development["scaffold_fold"].to_numpy(),
        params.seed, replicates, confidence,
    )
    n_groups = len(np.unique(components))
    logging.info("Fixed scaffold OOF: %d structures, %d groups, %d paired replicates (seed %s, level %s)",
                 len(y), n_groups, replicates, params.seed, confidence)
    logging.info("Exploratory conditional percentile intervals; no refits or multiplicity adjustment")
    return [
        dict(reference=params.reference, candidate=label, delta_brier=estimate, ci_lower=lo,
             ci_upper=hi, n_groups=n_groups, n_rows=len(y))
        for label, estimate, lo, hi in zip(probabilities, point, lower, upper, strict=True)
    ]


if __name__ == "__main__":
    sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
    from phase2_io import rule_log, write_tsv

    with rule_log(snakemake.log[0]):
        write_tsv(snakemake.output.table, OUTPUT_FIELDS, run(snakemake))
