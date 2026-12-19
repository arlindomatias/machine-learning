"""Allocate grouped holdout and CV manifests without fitting a model."""

import csv
import logging
import sys
from collections import Counter, defaultdict
from hashlib import file_digest
from pathlib import Path

import numpy as np
import sklearn
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, write_tsv


SOURCE_KEY = ("source", "source_version", "source_record_id")
STRUCTURE_FIELDS = ("inchikey", "connectivity", "parent_id", "tautomer_parent_id",
                    "related_form_group_id", "scaffold_id")
QC_FIELDS = ("design", "fold", "partition", "metric", "detail", "count", "denominator")
DEV_FIELDS = ("row_index", "structure_id", "y", "scaffold_fold", "random_fold")


def read_table(path, required):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or set(required) - set(header):
            raise ValueError(f"Invalid table schema: {path}")
        rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError(f"Invalid field count: {path}")
        return rows


def sha256(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_cohort(inputs, settings):
    view = settings["cohort"]
    index = read_table(inputs.index, ("row_index", "structure_id", "tautomer_status", *STRUCTURE_FIELDS))
    by_id = {row["structure_id"]: row for row in index}
    if ("" in by_id or len(by_id) != len(index)
            or sorted(int(row["row_index"]) for row in index) != list(range(len(index)))):
        raise ValueError("Feature index must map distinct structure IDs to all matrix offsets")

    membership = read_table(inputs.membership, (*SOURCE_KEY, "structure_id", "source_group",
                                              "linkage_status", view, "expanded_primary", "matched_transfer"))
    members = {}
    excluded = set()
    source_records = set()
    for row in membership:
        key = tuple(row[field] for field in SOURCE_KEY)
        if not all(key) or key in source_records:
            raise ValueError("Missing or repeated source record in cohort membership")
        source_records.add(key)
        structure_id = row["structure_id"]
        if row[view] == "1":
            if (row["source_group"] not in settings["source_groups"] or row["linkage_status"] != "matched"
                    or row["expanded_primary"] != "1" or row["matched_transfer"] != "0"
                    or structure_id not in by_id):
                raise ValueError("Strict membership includes ineligible evidence")
            members[key] = structure_id
        elif row[view] != "0":
            raise ValueError("Invalid strict membership flag")
        elif row["expanded_primary"] == "1" or row["matched_transfer"] == "1":
            excluded.add(structure_id)
    evidence_counts = Counter(members.values())
    if evidence_counts.keys() & excluded:
        raise ValueError("Strict structure overlaps an excluded view; review cohort eligibility")

    labels = {}
    for row in read_table(inputs.labels, ("view", "structure_id", "published_class", "evidence_count")):
        if row["view"] != view:
            continue
        structure_id = row["structure_id"]
        if structure_id in labels or int(row["evidence_count"]) != evidence_counts[structure_id]:
            raise ValueError("Strict labels and source evidence do not reconcile")
        labels[structure_id] = settings["labels"][row["published_class"]]
    if labels.keys() != evidence_counts.keys():
        raise ValueError("Strict labels and source membership have different structure IDs")

    references = defaultdict(set)
    for row in read_table(inputs.references, (*SOURCE_KEY, "reference_token")):
        key = tuple(row[field] for field in SOURCE_KEY)
        token = row["reference_token"]
        if key not in source_records or not token:
            raise ValueError("Invalid source record or token in reference table")
        if key in members:
            references[members[key]].add((*key[:2], token))
    rows = sorted((by_id[structure_id] for structure_id in labels), key=lambda row: int(row["row_index"]))
    if any(not row[field] for row in rows for field in ("inchikey", "connectivity", "parent_id",
                                                       "related_form_group_id", "tautomer_status")):
        raise ValueError("Missing required strict grouping metadata")
    if any(bool(row["tautomer_parent_id"]) != (row["tautomer_status"] == "Completed") for row in rows):
        raise ValueError("Tautomer ID does not agree with enumeration status")

    y = np.array([labels[row["structure_id"]] for row in rows], dtype=int)
    tokens = [references[row["structure_id"]] for row in rows]
    return rows, y, tokens, len(index)


def vector_groups(inputs, rows, index_size, representations, digests):
    feature_qc = read_table(inputs.feature_qc, ("feature_set", "rows", "columns", "dtype",
                                               "sha256", "row_index_sha256"))
    by_feature = {row["feature_set"]: row for row in feature_qc}
    if len(by_feature) != len(feature_qc) or by_feature.keys() != set(representations):
        raise ValueError("Feature QC does not enumerate the required representations")
    offsets = [int(row["row_index"]) for row in rows]
    vectors = {}
    for name in representations:
        spec = by_feature[name]
        if spec["row_index_sha256"] != digests["index"] or spec["sha256"] != digests[name]:
            raise ValueError(f"Frozen {name} matrix or row index differs from phase 3 QC")
        matrix = np.load(inputs[name], mmap_mode="r", allow_pickle=False)
        if (matrix.shape != (index_size, int(spec["columns"])) or int(spec["rows"]) != index_size
                or matrix.dtype.str != spec["dtype"]):
            raise ValueError(f"Invalid {name} matrix layout")
        strict_matrix = matrix[offsets]
        if not np.isfinite(strict_matrix).all():
            raise ValueError(f"Nonfinite strict feature values in {name}")
        _, equivalence = np.unique(strict_matrix, axis=0, return_inverse=True)
        vectors[f"{name}_vector"] = equivalence
    return vectors


def connected_components(size, relations):
    parent = list(range(size))

    def root(row):
        while row != parent[row]:
            parent[row] = parent[parent[row]]
            row = parent[row]
        return row

    for relation in relations:
        first = {}
        for row, value in enumerate(relation):
            if value == "":
                continue  # Missing structural IDs never create edges.
            left, right = sorted((root(row), root(first.setdefault(value, row))))
            parent[right] = left
    return [root(row) for row in range(size)]


def grouped_splits(y, groups, folds, seed):
    if any(len(np.unique(groups[y == label])) < folds for label in (0, 1)):
        raise ValueError(f"Too few class-bearing groups for {folds} stratified splits")
    splitter = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed)
    return splitter.split(np.zeros(len(y)), y, groups)


def allocate(y, base_groups, scaffold_groups, settings):
    fraction = settings["holdout_fraction"]
    candidates = grouped_splits(y, scaffold_groups, round(1 / fraction), settings["holdout_seed"])
    targets = np.bincount(y, minlength=2) * fraction

    def deviation(candidate):
        counts = np.bincount(y[candidate[1]], minlength=2)
        return np.sum(((counts - targets) / targets) ** 2)

    development, holdout = min(candidates, key=deviation)
    if abs(len(holdout) / len(y) - fraction) > settings["holdout_fraction_tolerance"]:
        raise ValueError("Selected scaffold holdout is outside the configured row-fraction tolerance")
    cv = {}
    for design, groups in (("scaffold", scaffold_groups), ("random", base_groups)):
        cv[design] = [(development[train], development[validation])
                      for train, validation in grouped_splits(
                          y[development], groups[development], settings["cv_folds"], settings[f"{design}_seed"])]
    return development, holdout, cv


def audit(rows, y, tokens, keys, development, holdout, cv):
    qc = []
    all_rows = set(range(len(rows)))

    def add(design, fold, partition, metric, detail, count, denominator=""):
        qc.append(dict(design=design, fold=fold, partition=partition, metric=metric,
                       detail=detail, count=count, denominator=denominator))

    def summarize(design, fold, partition, indices):
        count = len(indices)
        add(design, fold, partition, "structures", "", count, len(rows))
        for label, name in ((0, "BBB-"), (1, "BBB+")):
            support = np.count_nonzero(y[indices] == label)
            if not support:
                raise ValueError(f"No {name} support in {design} {fold} {partition}")
            add(design, fold, partition, "class_support", name, support, count)
        for field in ("base_component", "scaffold_component"):
            sizes = Counter(keys[field][i] for i in indices)
            add(design, fold, partition, "components", field, len(sizes))
            add(design, fold, partition, "largest_component", field, max(sizes.values()), count)
        add(design, fold, partition, "empty_murcko_scaffold", "",
            sum(not rows[i]["scaffold_id"] for i in indices), count)
        for status, n_rows in sorted(Counter(rows[i]["tautomer_status"] for i in indices).items()):
            add(design, fold, partition, "tautomer_status", status, n_rows, count)
        add(design, fold, partition, "structures_with_reference_tokens", "",
            sum(bool(tokens[i]) for i in indices), count)

    def compare(design, fold, left_name, left, right_name, right, expected):
        if set(left) & set(right) or set(left) | set(right) != expected:
            raise ValueError(f"Invalid partition coverage in {design} {fold}")
        for name, indices in ((left_name, left), (right_name, right)):
            summarize(design, fold, name, indices)
        for field, values in keys.items():
            left_keys = {values[i] for i in left} - {""}
            right_keys = {values[i] for i in right} - {""}
            shared = left_keys & right_keys
            if shared and not (design == "random_cv" and field in {"scaffold_id", "scaffold_component"}):
                raise ValueError(f"Forbidden shared {field} groups in {design} {fold}")
            add(design, fold, "overlap", "shared_keys", field, len(shared), len(left_keys | right_keys))
        left_tokens = set().union(*(tokens[i] for i in left))
        right_tokens = set().union(*(tokens[i] for i in right))
        shared_tokens = left_tokens & right_tokens
        add(design, fold, "overlap", "shared_keys", "reference_token", len(shared_tokens),
            len(left_tokens | right_tokens))
        for name, indices, other_tokens in ((left_name, left, right_tokens), (right_name, right, left_tokens)):
            add(design, fold, name, "structures_with_shared_reference_tokens", "",
                sum(bool(tokens[i] & other_tokens) for i in indices), len(indices))

    summarize("cohort", "", "strict", np.arange(len(rows)))
    compare("holdout", "", "development", development, "holdout", holdout, all_rows)
    assignments = {}
    for design, splits in cv.items():
        folds = {}
        for fold, (train, validation) in enumerate(splits):
            compare(f"{design}_cv", fold, "train", train, "validation", validation, set(development))
            if folds.keys() & set(validation):
                raise ValueError(f"Repeated validation rows in {design} CV")
            folds.update(dict.fromkeys(validation, fold))
        if folds.keys() != set(development):
            raise ValueError(f"Missing development rows in {design} CV")
        assignments[design] = folds
    return qc, assignments


def run(workflow):
    settings = workflow.params.settings
    inputs = workflow.input
    representations = workflow.params.representations
    input_names = ("index", "membership", "labels", "references", "feature_qc", "settings", "lock",
                   *representations)
    digests = {name: sha256(inputs[name]) for name in input_names}
    for name, digest in digests.items():
        logging.info("Input %s SHA-256: %s", name, digest)
    rows, y, tokens, index_size = load_cohort(inputs, settings)
    vectors = vector_groups(inputs, rows, index_size, representations, digests)
    keys = {field: [row[field] for row in rows] for field in ("structure_id", *STRUCTURE_FIELDS)}
    keys.update(vectors)
    base_groups = connected_components(len(rows), (keys["related_form_group_id"], *vectors.values()))
    scaffold_groups = connected_components(len(rows), (base_groups, keys["scaffold_id"]))
    keys.update(base_component=base_groups, scaffold_component=scaffold_groups)
    development, holdout, cv = allocate(y, np.array(base_groups), np.array(scaffold_groups), settings)
    qc, assignments = audit(rows, y, tokens, keys, development, holdout, cv)
    if any(sha256(inputs[name]) != digest for name, digest in digests.items()):
        raise ValueError("Frozen split inputs changed during generation")

    write_tsv(workflow.output.development, DEV_FIELDS, (
        dict(row_index=rows[i]["row_index"], structure_id=rows[i]["structure_id"], y=y[i],
             scaffold_fold=assignments["scaffold"][i], random_fold=assignments["random"][i])
        for i in sorted(development)
    ))
    write_tsv(workflow.output.holdout, ("structure_id",),
              (dict(structure_id=rows[i]["structure_id"]) for i in sorted(holdout)))
    write_tsv(workflow.output.qc, QC_FIELDS, qc)
    logging.info("Verified %d development and %d holdout structures with NumPy %s and scikit-learn %s",
                 len(development), len(holdout), np.__version__, sklearn.__version__)


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
