"""Audit quarantined structures and matched-cohort overlap from frozen evidence."""

import csv
import logging
import re
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from rdkit import Chem, rdBase
from rdkit.Chem.rdEnumerateStereoisomers import StereoEnumerationOptions, StereoisomerEnumerator

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import frozen_inputs, rule_log, write_tsv
from pubchem_identity import read_response


STEREO_STRATA = ("cohort_role", "source_group", "published_class", "linkage_reason")
STEREO_DIMENSIONS = (*STEREO_STRATA, "source_stereo", "candidate_stereo", "graph_comparison")
STEREO_FIELDS = (*STEREO_DIMENSIONS, "count", "denominator")
OVERLAP_FIELDS = ("metric", "unit", "cohort_role", "count", "denominator")
EVIDENCE_FIELDS = {
    *STEREO_STRATA, "source", "source_version", "linkage_status", "compound_id",
    "reported_smiles", "candidate_cids", "candidate_inchikey", "pubchem_request_id",
    "reference_as_reported",
}
COHORTS = ("primary", "transfer_only")
INCHIKEY = re.compile(r"[A-Z]{14}-[A-Z]{10}-[A-Z]")
ENUMERABLE_STEREO = {Chem.StereoType.Atom_Tetrahedral, Chem.StereoType.Bond_Double}
MAX_UNASSIGNED_STEREO_FEATURES = 10
RECORD_METRICS = (
    "reference_token_present",
    "full_inchikey_overlap",
    "connectivity_overlap",
    "reference_token_overlap",
    "full_inchikey_and_cohort_reference_token_overlap",
    "connectivity_and_cohort_reference_token_overlap",
    "full_inchikey_and_reference_token_overlap_with_same_record",
    "connectivity_and_reference_token_overlap_with_same_record",
    "any_overlap",
)


def read_tsv(path, required_fields):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not required_fields <= set(fields):
            raise ValueError(f"Required identity audit columns missing or duplicated in {path}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Incorrect number of fields in {path} at line {reader.line_num}")
            rows.append(row)
        return rows


def parse_smiles(smiles):
    mol = Chem.MolFromSmiles(smiles.strip())
    return mol if mol is not None and mol.GetNumAtoms() else None


def stereo_state(mol):
    if mol is None:
        return "unavailable"
    features = Chem.FindPotentialStereo(mol)
    specified = sum(feature.specified == Chem.StereoSpecified.Specified for feature in features)
    if not features:
        return "no_potential_stereo"
    if specified == len(features):
        return "fully_specified"
    if specified:
        return "partly_unspecified"
    return "fully_unspecified"


def stereo_stripped_smiles(mol):
    stripped = Chem.Mol(mol)
    Chem.RemoveStereochemistry(stripped)
    # Keep isotopes, charge, fragments and bond orders in the comparison.
    return Chem.MolToSmiles(stripped, isomericSmiles=True)


def stereo_completions(mol):
    features = Chem.FindPotentialStereo(mol)
    unassigned = sum(feature.specified != Chem.StereoSpecified.Specified for feature in features)
    if (mol.GetStereoGroups() or any(feature.type not in ENUMERABLE_STEREO for feature in features)
            or unassigned > MAX_UNASSIGNED_STEREO_FEATURES):
        return set()
    options = StereoEnumerationOptions(onlyUnassigned=True, tryEmbedding=False, maxIsomers=0)
    # Exhaustive for these bounded tetrahedral/double-bond assignments; no sampled matches.
    return {
        Chem.MolToSmiles(isomer, isomericSmiles=True)
        for isomer in StereoisomerEnumerator(mol, options, verbose=False)
    }


def compare_graphs(source, candidate, source_stereo, candidate_stereo):
    if source is None or candidate is None:
        return "not_comparable"
    if Chem.MolToSmiles(source, isomericSmiles=True) == Chem.MolToSmiles(candidate, isomericSmiles=True):
        return "same_isomeric_graph"
    if stereo_stripped_smiles(source) != stereo_stripped_smiles(candidate):
        return "different_stereo_stripped_graph"
    if source_stereo == candidate_stereo == "fully_specified":
        return "different_fully_specified_stereo"

    # A directional RDKit match can identify an extension of the other graph's
    # stereo assignments. Two non-matches do not distinguish disjoint assignments
    # from a conflict at a jointly specified site.
    candidate_extends = candidate.HasSubstructMatch(source, useChirality=True)
    source_extends = source.HasSubstructMatch(candidate, useChirality=True)
    if candidate_extends and not source_extends:
        return "candidate_adds_stereo"
    if source_extends and not candidate_extends:
        return "source_adds_stereo"

    source_completions = stereo_completions(source)
    candidate_completions = stereo_completions(candidate)
    if not source_completions or not candidate_completions:
        return "different_stereo_unresolved"
    if source_completions & candidate_completions:
        return "shared_stereo_completion"
    return "disjoint_stereo_completions"


def audit_stereo(evidence, snapshot):
    inputs = frozen_inputs(snapshot)
    if inputs is None:
        raise ValueError("The identity audit requires a frozen source manifest")
    requests = {}
    for path, row in inputs.items():
        request_id = row["request_id"]
        if request_id:
            if request_id in requests:
                raise ValueError("Frozen manifest contains repeated PubChem request IDs")
            requests[request_id] = path

    @cache
    def response(request_id):
        if request_id not in requests:
            raise ValueError("Evidence references a PubChem request outside the frozen manifest")
        _, records = read_response(requests[request_id])
        return {str(record["CID"]): record for record in records}

    counts = Counter()
    denominators = Counter()
    with rdBase.BlockLogs():
        for row in evidence:
            if row["linkage_status"] != "quarantined":
                continue
            stratum = tuple(row[field] for field in STEREO_STRATA)
            denominators[stratum] += 1
            source = parse_smiles(row["reported_smiles"])
            candidate = None
            cid = row["candidate_cids"]
            if cid and ";" not in cid and row["pubchem_request_id"]:
                identity = response(row["pubchem_request_id"]).get(cid)
                if identity is None:
                    raise ValueError("Evidence candidate CID is absent from its frozen response")
                if row["candidate_inchikey"] and row["candidate_inchikey"] != identity.get("InChIKey"):
                    raise ValueError("Evidence candidate InChIKey differs from its frozen response")
                candidate = parse_smiles(identity.get("SMILES", ""))
            source_stereo = stereo_state(source)
            candidate_stereo = stereo_state(candidate)
            graph = compare_graphs(source, candidate, source_stereo, candidate_stereo)
            counts[(*stratum, source_stereo, candidate_stereo, graph)] += 1

    return [
        dict(zip(STEREO_DIMENSIONS, dimensions), count=count,
             denominator=denominators[dimensions[:len(STEREO_STRATA)]])
        for dimensions, count in sorted(counts.items())
    ]


def audit_overlap(evidence, compounds, separator, missing_values):
    if not separator:
        raise ValueError("Reference token separator must be nonempty")
    key_by_id = {}
    for row in compounds:
        identifier, key = row["compound_id"], row["inchikey"]
        if not identifier or identifier in key_by_id or not INCHIKEY.fullmatch(key):
            raise ValueError("Compound table has a missing or duplicate ID or an invalid InChIKey")
        key_by_id[identifier] = key
    if len(set(key_by_id.values())) != len(key_by_id):
        raise ValueError("Compound table contains multiple rows for a full InChIKey")

    records = {role: [] for role in COHORTS}
    matched_ids = set()
    for row in evidence:
        if row["linkage_status"] != "matched":
            continue
        identifier = row["compound_id"]
        if identifier not in key_by_id:
            raise ValueError("A matched evidence record has no corresponding compound")
        matched_ids.add(identifier)
        role = row["cohort_role"]
        if role not in records:
            continue
        key = key_by_id[identifier]
        references = {
            (row["source"], row["source_version"], token)
            for part in row["reference_as_reported"].split(separator)
            if (token := part.strip()) and token not in missing_values
        }
        records[role].append((key, key.split("-", 1)[0], references))
    if matched_ids != key_by_id.keys():
        raise ValueError("Compound table contains identities without matched evidence")

    references_by_key = {}
    references_by_connectivity = {}
    reference_tokens = {}
    for role, rows in records.items():
        by_key = defaultdict(set)
        by_connectivity = defaultdict(set)
        tokens = set()
        for key, connectivity, references in rows:
            by_key[key].update(references)
            by_connectivity[connectivity].update(references)
            tokens.update(references)
        references_by_key[role] = by_key
        references_by_connectivity[role] = by_connectivity
        reference_tokens[role] = tokens

    overlap = []
    for role, other in (COHORTS, COHORTS[::-1]):
        own_keys, other_keys = references_by_key[role], references_by_key[other]
        own_blocks = references_by_connectivity[role]
        other_blocks = references_by_connectivity[other]
        own_tokens, other_tokens = reference_tokens[role], reference_tokens[other]

        def add(metric, unit, count, denominator):
            overlap.append(dict(metric=metric, unit=unit, cohort_role=role,
                                count=count, denominator=denominator))

        add("full_inchikey_overlap", "unique_full_inchikey",
            len(own_keys.keys() & other_keys.keys()), len(own_keys))
        add("connectivity_overlap", "unique_inchikey_connectivity_block",
            len(own_blocks.keys() & other_blocks.keys()), len(own_blocks))
        add("reference_token_overlap", "unique_reference_token",
            len(own_tokens & other_tokens), len(own_tokens))

        record_counts = Counter(dict.fromkeys(RECORD_METRICS, 0))
        compound_hits = defaultdict(set)
        for key, connectivity, references in records[role]:
            full_match = key in other_keys
            connectivity_match = connectivity in other_blocks
            token_match = bool(references & other_tokens)
            flags = {
                "reference_token_present": bool(references),
                "full_inchikey_overlap": full_match,
                "connectivity_overlap": connectivity_match,
                "reference_token_overlap": token_match,
                "full_inchikey_and_cohort_reference_token_overlap": full_match and token_match,
                "connectivity_and_cohort_reference_token_overlap": connectivity_match and token_match,
                "full_inchikey_and_reference_token_overlap_with_same_record": bool(
                    references & other_keys.get(key, set())
                ),
                "connectivity_and_reference_token_overlap_with_same_record": bool(
                    references & other_blocks.get(connectivity, set())
                ),
                "any_overlap": connectivity_match or token_match,
            }
            for metric, found in flags.items():
                record_counts[metric] += found
                if found:
                    compound_hits[metric].add(key)

        for metric in record_counts:
            add(metric, "matched_evidence_record", record_counts[metric], len(records[role]))
            add(metric, "matched_compound", len(compound_hits[metric]), len(own_keys))
    return overlap


def run(workflow):
    evidence = read_tsv(workflow.input.evidence, EVIDENCE_FIELDS)
    compounds = read_tsv(workflow.input.compounds, {"compound_id", "inchikey"})
    stereo = audit_stereo(evidence, Path(workflow.params.snapshot))
    overlap = audit_overlap(evidence, compounds, workflow.params.reference_separator,
                            set(workflow.config["source"]["missing_values"]))
    write_tsv(workflow.output.stereo, STEREO_FIELDS, stereo)
    write_tsv(workflow.output.overlap, OVERLAP_FIELDS, overlap)
    logging.info("Audited %d quarantines from %d evidence records and compared matched cohorts "
                 "using %d accepted compounds (RDKit %s)",
                 sum(row["count"] for row in stereo), len(evidence), len(compounds), rdBase.rdkitVersion)


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
