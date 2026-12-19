"""Derive structure-level views from frozen linkage without changing source evidence."""

import csv
import logging
import sys
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from pathlib import Path

from rdkit import Chem, rdBase
from rdkit.Chem import inchi
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds import MurckoScaffold

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import frozen_inputs, rule_log, write_tsv
from pubchem_identity import read_response


STRICT, EXPANDED, TRANSFER = "strict_primary", "expanded_primary", "matched_transfer"
VIEWS = (STRICT, EXPANDED, TRANSFER)
SOURCE_ID = ("source", "source_version", "source_record_id")
EVIDENCE_FIELDS = {
    *SOURCE_ID, "source_line_end", "source_group", "cohort_role", "published_class",
    "reference_as_reported", "reported_smiles", "reported_inchi", "linkage_status",
    "linkage_reason", "compound_id", "candidate_cids", "candidate_inchikey", "pubchem_request_id",
}
COMPOUND_FIELDS = {"compound_id", "inchi", "inchikey", "canonical_isomeric_smiles", "smiles"}
INDEX_FIELDS = (
    "row_index", "structure_id", "isomeric_smiles", "inchi", "inchikey", "connectivity",
    "parent_id", "tautomer_parent_id", "tautomer_status", "scaffold_id", "related_form_group_id",
)
MEMBERSHIP_FIELDS = (
    *SOURCE_ID, "source_line_end", "source_group", "linkage_status", "linkage_reason",
    "compound_id", "candidate_cids", "pubchem_request_id",
    "decision", "structure_id", *VIEWS,
)
LABEL_FIELDS = ("view", "structure_id", "published_class", "evidence_count")
REFERENCE_FIELDS = (*SOURCE_ID, "reference_token")
STRUCTURAL_FLAGS = (
    "full_inchikey", "connectivity", "parent_id", "tautomer_parent_id",
    "related_form_group_id", "scaffold_id",
)
OVERLAP_FLAGS = (
    *STRUCTURAL_FLAGS, "reference_token", "connectivity_and_reference_token_same_primary_record",
)
OVERLAP_FIELDS = ("primary_view", "structure_id", *OVERLAP_FLAGS)
QC_FIELDS = ("metric", "view", "unit", "source_group", "published_class", "detail", "count", "denominator")


def read_table(path, fields):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not fields <= set(header):
            raise ValueError(f"Input schema differs from the feature cohort contract: {path}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Incorrect field count in {path} at line {reader.line_num}")
            rows.append(row)
        return rows


def identifier(namespace, value):
    return f"{namespace}-{sha256(value.encode('utf-8')).hexdigest()}"


def molecule(smiles):
    mol = Chem.MolFromSmiles(smiles.strip())
    return mol if mol is not None and mol.GetNumAtoms() else None


def canonical(mol):
    return Chem.MolToSmiles(mol, isomericSmiles=True)


def matched_identity(row, compounds):
    compound = compounds[row["compound_id"]]
    source = molecule(row["reported_smiles"])
    candidate = molecule(compound["smiles"])
    if (source is None or candidate is None
            or canonical(source) != canonical(candidate)
            or canonical(candidate) != compound["canonical_isomeric_smiles"]
            or not compound["inchi"].startswith("InChI=1S/")
            or inchi.MolToInchi(source) != compound["inchi"]
            or inchi.InchiToInchiKey(compound["inchi"]) != compound["inchikey"]):
        raise ValueError(f"Frozen matched identity does not reconcile for {row['source_record_id']}")
    return compound["canonical_isomeric_smiles"], compound["inchi"], compound["inchikey"]


def expanded_identity(row, load_response, missing_values):
    cid = row["candidate_cids"]
    token = row["pubchem_request_id"]
    if not cid or ";" in cid or not token:
        return None, "expansion_no_unique_candidate"
    candidate = load_response(token).get(cid)
    if candidate is None or row["candidate_inchikey"] != candidate.get("InChIKey", ""):
        raise ValueError(f"Frozen expansion candidate does not reconcile for {row['source_record_id']}")

    source = molecule(row["reported_smiles"])
    retrieved = molecule(candidate.get("SMILES", ""))
    if source is None or retrieved is None:
        return None, "expansion_unusable_smiles"
    if not any(feature.specified != Chem.StereoSpecified.Specified
               for feature in Chem.FindPotentialStereo(source)):
        raise ValueError(f"Frozen stereo quarantine does not reconcile for {row['source_record_id']}")
    smiles = canonical(source)
    if smiles != canonical(retrieved):
        return None, "expansion_isomeric_graph_disagreement"

    source_inchi = inchi.MolToInchi(source)
    reported_inchi = row["reported_inchi"].strip()
    key = candidate.get("InChIKey", "")
    if (not source_inchi.startswith("InChI=1S/") or source_inchi != candidate.get("InChI")
            or (reported_inchi not in missing_values and reported_inchi != source_inchi)
            or not key or inchi.InchiToInchiKey(source_inchi) != key):
        return None, "expansion_inchi_disagreement"
    return (smiles, source_inchi, key), "expanded_stereo_concordant"


def derive_membership(evidence, compounds, snapshot, settings, missing_values):
    frozen = frozen_inputs(snapshot)
    if frozen is None:
        raise ValueError("Feature cohorts require a frozen source manifest")
    requests = {}
    for path, row in frozen.items():
        token = row["request_id"]
        if token:
            if token in requests:
                raise ValueError("Frozen source manifest contains a repeated request ID")
            requests[token] = path

    @cache
    def load_response(token):
        if token not in requests:
            raise ValueError("PubChem request is absent from the frozen manifest")
        _, records = read_response(requests[token])
        return {str(record["CID"]): record for record in records}

    overrides = {(item["source"], item["record_id"]) for item in settings["exclude_source_records"]}
    separator = settings["reference_separator"]
    if not separator:
        raise ValueError("Reference token separator must be nonempty")
    seen = set()
    found_overrides = set()
    structures = {}
    membership = []
    reference_rows = []
    labels_by_view = defaultdict(Counter)
    references_by_view = defaultdict(set)
    for row in evidence:
        record = tuple(row[field] for field in SOURCE_ID)
        if not all(record) or record in seen:
            raise ValueError("Evidence has a missing or repeated source record identifier")
        seen.add(record)
        references = {
            token for part in row["reference_as_reported"].split(separator)
            if (token := part.strip()) and token not in missing_values
        }
        reference_rows.extend(dict(zip(SOURCE_ID, record), reference_token=token)
                              for token in sorted(references))
        role = row["cohort_role"]
        status = row["linkage_status"]
        override = (row["source"], row["source_record_id"])
        identity = None
        views = ()
        if override in overrides:
            found_overrides.add(override)
            decision = "approved_name_structure_quarantine"
        elif role == "audit_only":
            decision = "audit_only_excluded"
        elif role not in {"primary", "transfer_only"}:
            raise ValueError(f"Evidence has an unknown cohort role: {role!r}")
        elif status == "matched":
            identity = matched_identity(row, compounds)
            decision = "matched_primary" if role == "primary" else "matched_transfer"
            views = (STRICT, EXPANDED) if role == "primary" else (TRANSFER,)
        elif (role == "primary" and status == "quarantined"
              and row["linkage_reason"] == settings["expansion_reason"]):
            identity, decision = expanded_identity(row, load_response, missing_values)
            if identity is not None:
                views = (EXPANDED,)
        else:
            decision = "not_eligible_under_approved_view"

        structure_id = ""
        if identity is not None:
            smiles, standard_inchi, key = identity
            structure_id = identifier("structure", smiles)
            structure = dict(structure_id=structure_id, isomeric_smiles=smiles, inchi=standard_inchi,
                             inchikey=key, connectivity=key.split("-", 1)[0])
            if structures.setdefault(structure_id, structure) != structure:
                raise ValueError(f"Accepted representations of an exact graph disagree: {structure_id}")
            for view in views:
                labels_by_view[view, structure_id][row["published_class"]] += 1
                references_by_view[view, structure_id].update((*record[:2], token) for token in references)

        membership.append({
            **{field: row[field] for field in MEMBERSHIP_FIELDS
               if field not in {"decision", "structure_id", *VIEWS}},
            "structure_id": structure_id,
            "decision": decision,
            **{view: int(view in views) for view in VIEWS},
        })

    if found_overrides != overrides:
        raise ValueError("At least one approved override is absent from the source evidence")

    labels = []
    for (view, structure_id), classes in sorted(labels_by_view.items()):
        if len(classes) != 1 or "" in classes:
            raise ValueError(f"Published classes conflict or are missing for {structure_id} in {view}")
        published_class, count = next(iter(classes.items()))
        labels.append(dict(view=view, structure_id=structure_id, published_class=published_class,
                           evidence_count=count))
    return structures, membership, labels, reference_rows, references_by_view


def group_structures(structures, settings):
    chooser = rdMolStandardize.LargestFragmentChooser(preferOrganic=True)
    enumerator = rdMolStandardize.TautomerEnumerator()
    enumerator.SetMaxTautomers(settings["max_tautomers"])
    enumerator.SetMaxTransforms(settings["max_tautomer_transforms"])
    for structure_id, row in sorted(structures.items()):
        mol = molecule(row["isomeric_smiles"])
        parent = chooser.choose(mol)
        Chem.RemoveStereochemistry(parent)
        result = enumerator.Enumerate(parent)
        # A limited enumeration does not establish a canonical family.
        tautomer_id = ""
        if result.status == rdMolStandardize.TautomerEnumeratorStatus.Completed:
            tautomer = enumerator.PickCanonical(result.tautomers)
            tautomer_id = identifier("tautomer-parent", canonical(tautomer))
        scaffold = MurckoScaffold.GetScaffoldForMol(parent)
        row.update(
            parent_id=identifier("parent", canonical(parent)),
            tautomer_parent_id=tautomer_id,
            tautomer_status=str(result.status),
            scaffold_id=identifier("scaffold", canonical(scaffold)) if scaffold.GetNumAtoms() else "",
        )

    # Union connectivity and the two parent relations transitively, excluding
    # empty grouping values. Scaffolds remain a separate, broader grouping.
    roots = {structure_id: structure_id for structure_id in structures}

    def root(structure_id):
        while roots[structure_id] != structure_id:
            roots[structure_id] = roots[roots[structure_id]]
            structure_id = roots[structure_id]
        return structure_id

    representatives = {}
    indexed = []
    for row_index, (structure_id, row) in enumerate(sorted(structures.items())):
        for field in ("connectivity", "parent_id", "tautomer_parent_id"):
            if row[field]:
                first = representatives.setdefault((field, row[field]), structure_id)
                first_root, current_root = sorted((root(first), root(structure_id)))
                roots[current_root] = first_root
        indexed.append(dict(row_index=row_index, **row))
    for row in indexed:
        row["related_form_group_id"] = identifier("related", root(row["structure_id"]))
    return indexed


def transfer_overlap(index, labels, references_by_view):
    by_id = {row["structure_id"]: row for row in index}
    ids_by_view = defaultdict(set)
    for row in labels:
        ids_by_view[row["view"]].add(row["structure_id"])

    field_by_flag = {flag: flag for flag in STRUCTURAL_FLAGS}
    field_by_flag["full_inchikey"] = "inchikey"
    overlap = []
    for view in (STRICT, EXPANDED):
        primary = [by_id[structure_id] for structure_id in sorted(ids_by_view[view])]
        values = {
            flag: {row[field] for row in primary if row[field]}
            for flag, field in field_by_flag.items()
        }
        primary_tokens = set()
        tokens_by_connectivity = defaultdict(set)
        for row in primary:
            tokens = references_by_view[view, row["structure_id"]]
            primary_tokens.update(tokens)
            tokens_by_connectivity[row["connectivity"]].update(tokens)

        for structure_id in sorted(ids_by_view[TRANSFER]):
            row = by_id[structure_id]
            tokens = references_by_view[TRANSFER, structure_id]
            overlap.append({
                "primary_view": view,
                "structure_id": structure_id,
                **{flag: int(row[field] in values[flag]) for flag, field in field_by_flag.items()},
                "reference_token": int(bool(tokens & primary_tokens)),
                "connectivity_and_reference_token_same_primary_record": int(
                    bool(tokens & tokens_by_connectivity[row["connectivity"]])
                ),
            })
    return overlap


def build_qc(evidence, membership, index, labels, reference_rows, overlap):
    qc = []

    def add(metric, unit, count, denominator, **dimensions):
        qc.append(dict(metric=metric, unit=unit, count=count, denominator=denominator, **dimensions))

    source_counts = Counter((row["source_group"], row["published_class"]) for row in evidence)
    dispositions = Counter(
        (row["source_group"], row["published_class"], member["decision"])
        for row, member in zip(evidence, membership, strict=True)
    )
    add("source_records_reconciled", "source_record", len(membership), len(evidence))
    for (group, label, decision), count in sorted(dispositions.items()):
        add("source_disposition", "source_record", count, source_counts[group, label],
            source_group=group, published_class=label, detail=decision)
    for view in VIEWS:
        view_labels = [row for row in labels if row["view"] == view]
        record_total = sum(row[view] for row in membership)
        if record_total != sum(row["evidence_count"] for row in view_labels):
            raise ValueError(f"Source and structure labels do not reconcile for {view}")
        add("view_membership", "source_record", record_total, len(evidence), view=view)
        add("view_membership", "distinct_structure", len(view_labels), len(index), view=view)
        record_strata = Counter(
            (row["source_group"], row["published_class"])
            for row, member in zip(evidence, membership, strict=True) if member[view]
        )
        for (group, label), count in sorted(record_strata.items()):
            add("view_membership", "source_record", count, source_counts[group, label],
                view=view, source_group=group, published_class=label)
        for label, count in sorted(Counter(row["published_class"] for row in view_labels).items()):
            add("view_membership", "distinct_structure", count, len(view_labels),
                view=view, published_class=label)
    add("feature_index", "distinct_structure", len(index), len(index))
    add("reference_coverage", "source_record",
        len({tuple(row[field] for field in SOURCE_ID) for row in reference_rows}), len(evidence))
    for flag in STRUCTURAL_FLAGS:
        field = "inchikey" if flag == "full_inchikey" else flag
        counts = Counter(row[field] for row in index if row[field])
        add("group_count", "group", len(counts), len(index), detail=flag)
        add("group_members", "distinct_structure", sum(counts.values()), len(index), detail=flag)
        add("members_in_non_singleton_group", "distinct_structure",
            sum(count for count in counts.values() if count > 1), len(index), detail=flag)
    for status, count in sorted(Counter(row["tautomer_status"] for row in index).items()):
        add("tautomer_enumeration", "distinct_structure", count, len(index), detail=status)
    for view in (STRICT, EXPANDED):
        flags = [row for row in overlap if row["primary_view"] == view]
        for flag in OVERLAP_FLAGS:
            add("matched_transfer_overlap", "distinct_transfer_structure",
                sum(row[flag] for row in flags), len(flags), view=view, detail=flag)
        add("matched_transfer_unshared_connectivity", "distinct_transfer_structure",
            sum(not row["connectivity"] for row in flags), len(flags), view=view)
    return qc


def run(workflow):
    evidence = read_table(workflow.input.evidence, EVIDENCE_FIELDS)
    compound_rows = read_table(workflow.input.compounds, COMPOUND_FIELDS)
    compounds = {row["compound_id"]: row for row in compound_rows}
    if ("" in compounds or len(compounds) != len(compound_rows)
            or set(compounds) != {row["compound_id"] for row in evidence if row["linkage_status"] == "matched"}):
        raise ValueError("Frozen compound table and matched evidence do not reconcile")
    with rdBase.BlockLogs():
        structures, membership, labels, references, references_by_view = derive_membership(
            evidence, compounds, Path(workflow.params.snapshot), workflow.params.cohort,
            {"", *workflow.params.missing},
        )
        index = group_structures(structures, workflow.params.grouping)
    overlap = transfer_overlap(index, labels, references_by_view)
    qc = build_qc(evidence, membership, index, labels, references, overlap)
    write_tsv(workflow.output.index, INDEX_FIELDS, index)
    write_tsv(workflow.output.membership, MEMBERSHIP_FIELDS, membership)
    write_tsv(workflow.output.labels, LABEL_FIELDS, labels)
    write_tsv(workflow.output.references, REFERENCE_FIELDS, references)
    write_tsv(workflow.output.overlap, OVERLAP_FIELDS, overlap)
    write_tsv(workflow.output.qc, QC_FIELDS, qc)
    logging.info("Reconciled %d source records and %d unique eligible structures with RDKit %s",
                 len(membership), len(index), rdBase.rdkitVersion)


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
