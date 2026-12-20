"""Audit numerical B3DB structure overlap against the frozen strict development set."""

import csv
import io
import logging
import re
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

from rdkit import Chem, rdBase
from rdkit.Chem import inchi

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import read_json, rule_log, write_tsv


REGRESSION_HEADER = {
    "NO.", "compound_name", "IUPAC_name", "SMILES", "CID", "logBB", "Inchi",
    "reference", "group", "comments",
}
MISSING_VALUES = {"", "NA", "NaN", "None"}
CID_PATTERN = re.compile(r"[1-9][0-9]*")
ROW_INDEX_PATTERN = re.compile(r"0|[1-9][0-9]*")
SMILES_PARSER = Chem.SmilesParserParams()
SMILES_PARSER.parseName = False
SMILES_PARSER.allowCXSMILES = False


class Identity(NamedTuple):
    smiles: str
    standard_inchi: str
    inchikey: str

    @property
    def connectivity(self):
        return self.inchikey.split("-", 1)[0] if self.inchikey else ""


def read_frozen_tsv(path, expected_hash, fields, *, expected_header=None):
    """Project only the required columns from the exact verified bytes."""
    content = Path(path).read_bytes()
    if sha256(content).hexdigest() != expected_hash:
        raise ValueError(f"Frozen input SHA-256 mismatch: {path}")
    reader = csv.reader(io.StringIO(content.decode("utf-8"), newline=""),
                        delimiter="\t", strict=True)
    header = next(reader, [])
    required = set(fields) if expected_header is None else expected_header
    names = set(header)
    if (len(header) != len(names) or not required <= names
            or (expected_header is not None and names != required)):
        raise ValueError(f"Unexpected TSV header: {path}")
    positions = [header.index(field) for field in fields]
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"Incorrect TSV field count: {path}:{reader.line_num}")
        yield tuple(row[position] for position in positions)


def chemical_identity(smiles):
    mol = Chem.MolFromSmiles(smiles.strip(), SMILES_PARSER)
    if mol is None or not mol.GetNumAtoms():
        return None
    graph = Chem.MolToSmiles(mol, isomericSmiles=True)
    standard_inchi = inchi.MolToInchi(mol)
    key = inchi.InchiToInchiKey(standard_inchi) if standard_inchi.startswith("InChI=1S/") else ""
    return Identity(graph, standard_inchi, key or "")


def development_structures(inputs, hashes):
    development = {}
    offsets = set()
    for sid, offset in read_frozen_tsv(
        inputs.development, hashes["development"], ("structure_id", "row_index")
    ):
        if not sid or sid in development or offset in offsets or not ROW_INDEX_PATTERN.fullmatch(offset):
            raise ValueError("Invalid or repeated structure ID or row index in development manifest")
        development[sid] = offset
        offsets.add(offset)
    if not development:
        raise ValueError("The development manifest is empty")

    indexed = {}
    for sid, offset, smiles, standard_inchi, key, connectivity in read_frozen_tsv(
        inputs.index, hashes["index"],
        ("structure_id", "row_index", "isomeric_smiles", "inchi", "inchikey", "connectivity"),
    ):
        if sid not in development:
            continue
        expected_sid = f"structure-{sha256(smiles.encode('utf-8')).hexdigest()}"
        identity = Identity(smiles, standard_inchi, key)
        if (sid in indexed or sid != expected_sid or offset != development[sid]
                or not key or connectivity != identity.connectivity):
            raise ValueError(f"Development identity does not reconcile with the row index: {sid}")
        indexed[sid] = identity
    if indexed.keys() != development.keys():
        raise ValueError("Development structures are missing from the row index")

    strict_members = set()
    for sid, strict, compound_id in read_frozen_tsv(
        inputs.membership, hashes["membership"], ("structure_id", "strict_primary", "compound_id")
    ):
        if sid not in development:
            continue
        if strict == "1":
            if compound_id != indexed[sid].inchikey:
                raise ValueError(f"Strict compound ID disagrees with the row index: {sid}")
            strict_members.add(sid)
        elif strict != "0":
            raise ValueError(f"Invalid strict membership flag: {sid}")
    if strict_members != development.keys():
        raise ValueError("Some development structures lack strict membership")

    required_compounds = {identity.inchikey for identity in indexed.values()}
    compounds = {}
    for compound_id, cid, smiles, canonical_smiles, standard_inchi, key in read_frozen_tsv(
        inputs.compounds, hashes["compounds"],
        ("compound_id", "cid", "smiles", "canonical_isomeric_smiles", "inchi", "inchikey"),
    ):
        if compound_id not in required_compounds:
            continue
        identity = chemical_identity(smiles)
        if (compound_id in compounds or key != compound_id or not CID_PATTERN.fullmatch(cid)
                or identity != Identity(canonical_smiles, standard_inchi, key)):
            raise ValueError(f"Invalid or repeated strict compound: {compound_id}")
        compounds[compound_id] = identity, cid

    for sid, identity in indexed.items():
        compound = compounds.get(identity.inchikey)
        if compound is None or compound[0] != identity:
            raise ValueError(f"Strict compound identity does not reconcile with the row index: {sid}")
        yield sid, identity, compound[1]


def reported_cids(field):
    """Parse the pinned numerical export's pipe-delimited integral CID values."""
    values = set()
    for part in field.strip().removesuffix("|").split("|"):
        token = part.strip()
        if token in MISSING_VALUES or token == "nan":
            continue
        cid = token.removesuffix(".0")
        if not CID_PATTERN.fullmatch(cid):
            raise ValueError("Invalid numerical CID token")
        values.add(cid)
    return values


def classify(identity, reported_inchi, reported_cid, candidates):
    reported_inchi = reported_inchi.strip()
    cids = reported_cids(reported_cid)
    inchi_reported = reported_inchi not in MISSING_VALUES
    reported_inchi_hits = candidates["inchi"].get(reported_inchi, set())
    cid_hits = set().union(*(candidates["cid"].get(cid, set()) for cid in cids))
    audit_ids = reported_inchi_hits | cid_hits
    if identity is None:
        return "", "missing_or_invalid_smiles", audit_ids
    if not identity.inchikey:
        return "", "unusable_standard_inchi", audit_ids

    exact = candidates["exact"].get(identity, set())
    same_inchi = candidates["inchi"].get(identity.standard_inchi, set())
    same_connectivity = candidates["connectivity"].get(identity.connectivity, set())
    # Retain all candidates at the strongest observed structural tier and
    # preserve any competing development IDs named by the reported identifiers.
    audit_ids |= exact or same_inchi or same_connectivity
    if len(cids) > 1:
        return "", "ambiguous_reported_cid", audit_ids

    inchi_conflict = inchi_reported and reported_inchi != identity.standard_inchi
    # An unrecognized CID cannot be assessed offline unless the graph already
    # has an exact development match with a different frozen CID.
    cid_conflict = bool(cids) and bool(exact or cid_hits) and exact.isdisjoint(cid_hits)
    if inchi_conflict and cid_conflict:
        return "", "discordant_reported_inchi_and_cid", audit_ids
    if inchi_conflict:
        return "", "discordant_reported_inchi", audit_ids
    if cid_conflict:
        return "", "discordant_reported_cid", audit_ids
    if len(cid_hits) > 1:
        return "", "ambiguous_reported_cid", audit_ids
    if len(exact) > 1:
        return "", "ambiguous_exact", audit_ids
    if exact:
        return next(iter(exact)), "exact", audit_ids
    if same_inchi:
        status = "ambiguous_inchi" if len(same_inchi) > 1 else "inchi_only"
        return "", status, audit_ids
    if same_connectivity:
        status = "ambiguous_connectivity" if len(same_connectivity) > 1 else "connectivity_only"
        return "", status, audit_ids
    return "", "no_development_match", audit_ids


def main(workflow):
    receipt = read_json(workflow.input.receipt)
    expected_rows = receipt["rows"]
    if type(expected_rows) is not int or expected_rows < 0:
        raise ValueError("Invalid regression row count in the receipt")

    candidates = {key: defaultdict(set) for key in ("exact", "inchi", "connectivity", "cid")}
    with rdBase.BlockLogs():
        for sid, identity, cid in development_structures(workflow.input, workflow.params.hashes):
            candidates["exact"][identity].add(sid)
            candidates["inchi"][identity.standard_inchi].add(sid)
            candidates["connectivity"][identity.connectivity].add(sid)
            candidates["cid"][cid].add(sid)

        links = []
        seen_ids = set()
        for record_id, smiles, reported_inchi, reported_cid in read_frozen_tsv(
            workflow.input.regression, receipt["sha256"], ("NO.", "SMILES", "Inchi", "CID"),
            expected_header=REGRESSION_HEADER,
        ):
            if not record_id.strip() or record_id in seen_ids:
                raise ValueError("Missing or repeated NO. in the numerical B3DB input")
            seen_ids.add(record_id)
            sid, status, audit_ids = classify(
                chemical_identity(smiles), reported_inchi, reported_cid, candidates
            )
            links.append(dict(regression_id=record_id, structure_id=sid, status=status,
                              candidate_ids=";".join(sorted(audit_ids))))

    if len(links) != expected_rows:
        raise ValueError("Regression row count differs from the verification receipt")
    counts = Counter(link["status"] for link in links)
    write_tsv(workflow.output.links, ("regression_id", "structure_id", "status", "candidate_ids"), links)
    write_tsv(workflow.output.qc, ("status", "count"),
              (dict(status=status, count=count) for status, count in sorted(counts.items())))
    logging.info("Audited %d numerical records; status counts: %s", len(links), dict(sorted(counts.items())))


with rule_log(snakemake.log[0]):
    main(snakemake)
