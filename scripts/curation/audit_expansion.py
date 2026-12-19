"""Audit expanded-only structural eligibility against frozen scaffold folds."""

import csv
import json
import logging
import sys
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from pathlib import Path

import numpy as np


MATRIX_NAMES = {"FS01", "FS04", "FS05", "FS07"}
TABLE_NAMES = ("development", "holdout", "index", "membership")
FOLDS = tuple(range(5))
HOLDOUT = "holdout"
REASONS = {
    (False, False): "eligible", (True, False): "holdout",
    (False, True): "validation", (True, True): "both",
}
SOURCE_KEY = ("source", "source_version", "source_record_id")
FLAGS = ("strict_primary", "expanded_primary", "matched_transfer")
GROUP_KEYS = ("related_form_group_id", "scaffold_id")
QC_FIELDS = ("fold", "metric", "detail", "count", "denominator")
ELIGIBILITY_FIELDS = ("structure_id", "row_index", "fold", "eligible", "component_id", "reason")
GROUP_FIELDS = ("structure_id", "component_id")


def read_table(path, fields, *, exact=False):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        header = set(reader.fieldnames or ())
        if len(header) != len(reader.fieldnames or ()) or (
            header != set(fields) if exact else not set(fields) <= header
        ):
            raise ValueError(f"Invalid TSV schema: {path}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Invalid TSV field count: {path}:{reader.line_num}")
            rows.append({field: row[field] for field in fields})
        return rows


def unique_structures(rows, table):
    by_id = {row["structure_id"]: row for row in rows}
    if len(by_id) != len(rows) or any(not structure_id.strip() for structure_id in by_id):
        raise ValueError(f"Missing or repeated structure ID in {table}")
    return by_id


def frozen_paths(workflow):
    hashes = workflow.params.hashes
    names = tuple(workflow.params.matrix_names)
    matrices = dict(zip(names, workflow.input.matrices, strict=True))
    if (len(names) != len(MATRIX_NAMES) or set(names) != MATRIX_NAMES
            or set(hashes) != {*TABLE_NAMES, "matrices"} or set(hashes["matrices"]) != MATRIX_NAMES):
        raise ValueError("Supply all frozen table hashes and all four named matrix paths and hashes")
    if len({Path(path).resolve() for path in matrices.values()}) != len(MATRIX_NAMES):
        raise ValueError("The four frozen matrix paths must be distinct")
    inputs = {name: (workflow.input[name], hashes[name]) for name in TABLE_NAMES}
    inputs.update({name: (path, hashes["matrices"][name]) for name, path in matrices.items()})
    return inputs, matrices


def verify_hashes(inputs, *, log=False):
    for name, (path, expected) in inputs.items():
        with Path(path).open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"Frozen input SHA-256 mismatch for {name}: {actual}")
        if log:
            logging.info("Input %s SHA-256: %s", name, actual)


def load_cohort(inputs):
    index = unique_structures(
        read_table(inputs.index, ("structure_id", "row_index", "tautomer_status", *GROUP_KEYS)), "feature index",
    )
    offsets = {structure_id: int(row["row_index"]) for structure_id, row in index.items()}
    if sorted(offsets.values()) != list(range(len(index))):
        raise ValueError("Feature index is not a bijection between structure IDs and matrix offsets")

    strict, expanded_only, transfer, source_records = set(), set(), set(), set()
    addition_records = Counter()
    fields = (*SOURCE_KEY, "source_group", "structure_id", "linkage_status", "decision", *FLAGS)
    for row in read_table(inputs.membership, fields):
        key = tuple(row[field] for field in SOURCE_KEY)
        if not all(key) or key in source_records:
            raise ValueError("Missing or repeated source record in cohort membership")
        source_records.add(key)
        if any(row[field] not in {"0", "1"} for field in FLAGS):
            raise ValueError(f"Invalid cohort membership flag for {key}")
        is_strict, is_expanded, is_transfer = (row[field] == "1" for field in FLAGS)
        structure_id = row["structure_id"]
        if row["decision"] == "approved_name_structure_quarantine" and any(
            (structure_id, is_strict, is_expanded, is_transfer)
        ):
            raise ValueError(f"Quarantined name/structure conflict has cohort membership: {key}")
        if is_transfer:
            transfer.add(structure_id)
        if not (is_strict or is_expanded):
            continue
        if (row["source_group"] not in {"A", "B"} or is_transfer or not is_expanded
                or structure_id not in index):
            raise ValueError(f"Primary membership includes ineligible evidence: {key}")
        if is_strict:
            if (row["linkage_status"], row["decision"]) != ("matched", "matched_primary"):
                raise ValueError(f"Invalid strict membership for {key}")
            strict.add(structure_id)
        else:
            if (row["linkage_status"], row["decision"]) != ("quarantined", "expanded_stereo_concordant"):
                raise ValueError(f"Invalid expanded-only membership for {key}")
            expanded_only.add(structure_id)
            addition_records[row["source_group"]] += 1
    if strict & expanded_only or (strict | expanded_only) & transfer:
        raise ValueError("Primary structures overlap another cohort by exact structure ID; review membership")

    development = unique_structures(
        read_table(inputs.development, ("structure_id", "row_index", "scaffold_fold")), "development manifest",
    )
    holdout = unique_structures(read_table(inputs.holdout, ("structure_id",), exact=True), "holdout IDs")
    if (not holdout or development.keys() & holdout.keys()
            or (development.keys() | holdout.keys()) != strict):
        raise ValueError("Frozen holdout and development IDs must partition exactly the strict cohort")
    partitions = dict.fromkeys(holdout, HOLDOUT)
    for structure_id, row in development.items():
        if int(row["row_index"]) != offsets[structure_id]:
            raise ValueError("Frozen development and feature index offsets differ")
        partitions[structure_id] = int(row["scaffold_fold"])
    if {partitions[structure_id] for structure_id in development} != set(FOLDS):
        raise ValueError("Development manifest must contain the five frozen scaffold folds, 0 through 4")
    primary = strict | expanded_only
    if any(not index[structure_id]["related_form_group_id"].strip() for structure_id in primary):
        raise ValueError("Missing required related-form grouping metadata in a primary structure")
    return index, offsets, partitions, expanded_only, addition_records


def duplicate_groups(structures, values):
    groups = defaultdict(set)
    for structure_id, value in zip(structures, values, strict=True):
        if value != "":
            groups[value].add(structure_id)
    return [group for group in groups.values() if len(group) > 1]


def build_links(index, offsets, primary, matrices):
    rows = sorted(primary, key=offsets.__getitem__)
    links = {
        field: duplicate_groups(rows, (index[structure_id][field] for structure_id in rows))
        for field in GROUP_KEYS
    }
    for name, matrix in matrices:
        if (matrix.ndim != 2 or matrix.shape[0] != len(index) or matrix.shape[1] == 0
                or matrix.dtype.kind not in "iuf"):
            raise ValueError(f"Invalid {name} feature matrix layout")
        vectors = matrix[[offsets[structure_id] for structure_id in rows]]
        if not np.isfinite(vectors).all():
            raise ValueError(f"Nonfinite primary feature values in {name}")
        # Phase 4 compares exact numeric rows, including equivalence of signed zeros.
        _, equivalence = np.unique(vectors, axis=0, return_inverse=True)
        links[f"{name}_vector"] = duplicate_groups(rows, equivalence)
    return links


def components(structures, links):
    parent = {structure_id: structure_id for structure_id in structures}

    def root(structure_id):
        while structure_id != parent[structure_id]:
            parent[structure_id] = parent[parent[structure_id]]
            structure_id = parent[structure_id]
        return structure_id

    for groups in links.values():
        for members in groups:
            retained = members & structures
            if len(retained) >= 2:
                anchor = min(retained)
                for structure_id in retained:
                    left, right = sorted((root(anchor), root(structure_id)))
                    parent[right] = left
    return {structure_id: root(structure_id) for structure_id in structures}


def audit(index, offsets, partitions, expanded_only, addition_records, links):
    strict = set(partitions)
    strict_roots = components(strict, links)
    frozen_parts = defaultdict(set)
    for structure_id, anchor in strict_roots.items():
        frozen_parts[anchor].add(partitions[structure_id])
    if any(len(parts) != 1 for parts in frozen_parts.values()):
        raise ValueError("A strict-only structural component crosses frozen partitions")

    primary = strict | expanded_only
    roots = components(primary, links)
    members = defaultdict(set)
    for structure_id, anchor in roots.items():
        members[anchor].add(structure_id)
    component_ids = {
        anchor: "component-" + sha256(json.dumps(sorted(rows)).encode("utf-8")).hexdigest()
        for anchor, rows in members.items()
    }
    strict_groups = {anchor: {strict_roots[row] for row in rows & strict} for anchor, rows in members.items()}
    parts_by_root = {anchor: {partitions[row] for row in rows & strict} for anchor, rows in members.items()}

    qc = []

    def add(metric, count, denominator, *, detail="", fold=""):
        qc.append(dict(fold=fold, metric=metric, detail=detail, count=count, denominator=denominator))

    n_expanded = len(expanded_only)
    holdout_size = sum(part == HOLDOUT for part in partitions.values())
    add("strict_structures", len(strict), len(primary))
    add("strict_holdout_structures", holdout_size, len(strict))
    add("strict_development_structures", len(strict) - holdout_size, len(strict))
    add("strict_components", len(frozen_parts), len(strict))
    add("expanded_only_structures", n_expanded, len(primary))
    for source_group in ("A", "B"):
        add("expanded_only_evidence_records", addition_records[source_group], sum(addition_records.values()),
            detail=source_group)
    add("union_components", len(members), len(primary))
    add("largest_union_component", max(map(len, members.values())), len(primary))
    for detail, rows in (("strict", strict), ("expanded_only", expanded_only)):
        add("empty_scaffold", sum(not index[row]["scaffold_id"] for row in rows), len(rows), detail=detail)
        add("incomplete_tautomer_enumeration", sum(index[row]["tautomer_status"] != "Completed" for row in rows),
            len(rows), detail=detail)

    direct_targets = defaultdict(set)
    for name, groups in links.items():
        direct = set()
        for group in groups:
            targets = {strict_roots[row] for row in group & strict}
            if targets:
                for row in group & expanded_only:
                    direct.add(row)
                    direct_targets[row].update(targets)
        add("expanded_only_direct_strict_links", len(direct), n_expanded, detail=name)
    direct_multilinks = {row for row, targets in direct_targets.items() if len(targets) > 1}
    multilinks = {anchor for anchor, targets in strict_groups.items() if len(targets) > 1}
    transitive_multilinks = {anchor for anchor in multilinks if not members[anchor] & direct_multilinks}
    add("expanded_only_direct_multilink_structures", len(direct_multilinks), n_expanded)
    add("multilink_components", len(multilinks), len(members))
    add("multilink_components", len(transitive_multilinks), len(multilinks), detail="no_direct_multilink_structure")
    for anchor in sorted(multilinks):
        parts = parts_by_root[anchor]
        logging.warning(
            "Review %s: merged %d strict components; holdout=%s, development_folds=%s, "
            "expanded_only=%d, direct_multilink_structures=%d",
            component_ids[anchor], len(strict_groups[anchor]), HOLDOUT in parts, sorted(parts - {HOLDOUT}),
            len(members[anchor] & expanded_only), len(members[anchor] & direct_multilinks),
        )
    for detail, bridged in (
        ("any", {anchor for anchor, parts in parts_by_root.items() if len(parts) > 1}),
        ("holdout_development", {anchor for anchor, parts in parts_by_root.items()
                                 if HOLDOUT in parts and len(parts) > 1}),
        ("development_folds", {anchor for anchor, parts in parts_by_root.items() if len(parts - {HOLDOUT}) > 1}),
    ):
        add("bridged_components", len(bridged), len(members), detail=detail)
        add("expanded_only_structures_in_bridged_components", sum(len(members[a] & expanded_only) for a in bridged),
            n_expanded, detail=detail)

    eligibility = []
    expanded_rows = sorted(expanded_only, key=offsets.__getitem__)
    expanded_roots = {roots[row] for row in expanded_rows}
    for fold in FOLDS:
        reasons = {anchor: REASONS[HOLDOUT in parts_by_root[anchor], fold in parts_by_root[anchor]]
                   for anchor in expanded_roots}
        counts = Counter()
        for row in expanded_rows:
            anchor = roots[row]
            reason = reasons[anchor]
            counts[reason] += 1
            eligibility.append(dict(structure_id=row, row_index=offsets[row], fold=fold,
                                    eligible=int(reason == "eligible"), component_id=component_ids[anchor],
                                    reason=reason))
        component_counts = Counter(reasons.values())
        for reason in REASONS.values():
            add("expanded_only_structures", counts[reason], n_expanded, detail=reason, fold=fold)
            add("expanded_only_components", component_counts[reason], len(expanded_roots), detail=reason, fold=fold)
        train = {row for row, part in partitions.items() if part not in {HOLDOUT, fold}}
        train_roots = {roots[row] for row in train}
        eligible_roots = {anchor for anchor, reason in reasons.items() if reason == "eligible"}
        add("strict_training_structures", len(train), len(strict) - holdout_size, fold=fold)
        add("strict_validation_structures", sum(p == fold for p in partitions.values()),
            len(strict) - holdout_size, fold=fold)
        add("strict_training_structures_in_blocked_addition_components",
            sum(roots[row] in reasons and reasons[roots[row]] != "eligible" for row in train),
            len(train), fold=fold)
        add("strict_training_components", len({strict_roots[row] for row in train}), len(train), fold=fold)
        add("augmented_training_components", len(train_roots | eligible_roots), len(train) + counts["eligible"],
            fold=fold)

    groups = [dict(structure_id=row, component_id=component_ids[roots[row]])
              for row in sorted((row for row in primary if partitions.get(row) != HOLDOUT), key=offsets.__getitem__)]
    return qc, eligibility, groups


def run(workflow):
    frozen, matrix_paths = frozen_paths(workflow)
    verify_hashes(frozen, log=True)
    index, offsets, partitions, expanded_only, addition_records = load_cohort(workflow.input)
    matrices = ((name, np.load(path, mmap_mode="r", allow_pickle=False)) for name, path in matrix_paths.items())
    links = build_links(index, offsets, partitions.keys() | expanded_only, matrices)
    qc, eligibility, groups = audit(index, offsets, partitions, expanded_only, addition_records, links)
    verify_hashes(frozen)
    write_tsv(workflow.output.eligibility, ELIGIBILITY_FIELDS, eligibility)
    write_tsv(workflow.output.groups, GROUP_FIELDS, groups)
    write_tsv(workflow.output.qc, QC_FIELDS, qc)
    logging.info("Audited %d expanded-only structures over %d frozen folds with NumPy %s",
                 len(expanded_only), len(FOLDS), np.__version__)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
    from phase2_io import rule_log, write_tsv

    with rule_log(snakemake.log[0]):
        run(snakemake)
