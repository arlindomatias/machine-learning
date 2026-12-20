"""Audit assay structure overlap with the frozen strict development set."""

import csv
import io
import logging
import re
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from rdkit import Chem, rdBase
from rdkit.Chem import inchi

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, write_tsv


ASSAY_FIELDS = (
    "PUBCHEM_RESULT_TAG", "PUBCHEM_SID", "PUBCHEM_CID", "PUBCHEM_EXT_DATASOURCE_SMILES",
)
LINK_FIELDS = ("result_tag", "sid", "cid", "status", "structure_id")
POSITIVE_ID = re.compile(r"[1-9][0-9]*")
ROW_INDEX = re.compile(r"0|[1-9][0-9]*")
SMILES_PARSER = Chem.SmilesParserParams()
SMILES_PARSER.parseName = False
SMILES_PARSER.allowCXSMILES = False


def read_frozen_rows(path, digest, fields, *, delimiter="\t"):
    """Verify the bytes that are parsed and yield only the requested columns."""
    content = Path(path).read_bytes()
    if sha256(content).hexdigest() != digest:
        raise ValueError(f"Frozen input SHA-256 mismatch: {path}")
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""),
                        delimiter=delimiter, strict=True)
    header = next(reader, [])
    if len(set(header)) != len(header) or not set(fields) <= set(header):
        raise ValueError(f"Unexpected header: {path}")
    positions = [header.index(field) for field in fields]
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"Incorrect field count: {path}:{reader.line_num}")
        yield tuple(row[position] for position in positions)


def parse_smiles(smiles):
    return Chem.MolFromSmiles(smiles.strip(), SMILES_PARSER)


def chemical_identity(mol):
    graph = Chem.MolToSmiles(mol, isomericSmiles=True)
    standard_inchi = inchi.MolToInchi(mol)
    key = inchi.InchiToInchiKey(standard_inchi) if standard_inchi.startswith("InChI=1S/") else ""
    return graph, standard_inchi, key or ""


def development_candidates(inputs, hashes):
    development = {}
    offsets = set()
    for structure_id, offset in read_frozen_rows(
        inputs.development, hashes["development"], ("structure_id", "row_index")
    ):
        if (not structure_id or structure_id in development or offset in offsets
                or not ROW_INDEX.fullmatch(offset)):
            raise ValueError("Invalid or repeated development structure ID or row index")
        development[structure_id] = offset
        offsets.add(offset)
    if not development:
        raise ValueError("Empty development manifest")

    identities = {}
    for structure_id, offset, graph, standard_inchi, key, connectivity in read_frozen_rows(
        inputs.index, hashes["index"],
        ("structure_id", "row_index", "isomeric_smiles", "inchi", "inchikey", "connectivity"),
    ):
        if structure_id not in development:
            continue
        graph_id = f"structure-{sha256(graph.encode('utf-8')).hexdigest()}"
        if (structure_id in identities or structure_id != graph_id
                or offset != development[structure_id] or not key
                or connectivity != key.split("-", 1)[0]):
            raise ValueError(f"Development identity disagrees with the row index: {structure_id}")
        identities[structure_id] = graph, standard_inchi, key
    if identities.keys() != development.keys():
        raise ValueError("Development structures are missing from the row index")

    strict = set()
    for structure_id, flag, compound_id in read_frozen_rows(
        inputs.membership, hashes["membership"], ("structure_id", "strict_primary", "compound_id")
    ):
        if structure_id not in development:
            continue
        if flag == "1":
            if compound_id != identities[structure_id][2]:
                raise ValueError(f"Strict compound ID disagrees with the row index: {structure_id}")
            strict.add(structure_id)
        elif flag != "0":
            raise ValueError(f"Invalid strict membership flag: {structure_id}")
    if strict != development.keys():
        raise ValueError("Some development structures lack strict membership")

    expected_compounds = {identity[2] for identity in identities.values()}
    compounds = {}
    for compound_id, cid, smiles, graph, standard_inchi, key in read_frozen_rows(
        inputs.compounds, hashes["compounds"],
        ("compound_id", "cid", "smiles", "canonical_isomeric_smiles", "inchi", "inchikey"),
    ):
        if compound_id not in expected_compounds:
            continue
        mol = parse_smiles(smiles)
        frozen_identity = graph, standard_inchi, key
        if (compound_id in compounds or key != compound_id or not POSITIVE_ID.fullmatch(cid)
                or mol is None or not mol.GetNumAtoms() or chemical_identity(mol) != frozen_identity):
            raise ValueError(f"Invalid or repeated strict compound: {compound_id}")
        compounds[compound_id] = frozen_identity, cid

    candidates = {tier: defaultdict(set) for tier in ("exact", "inchi", "connectivity", "cid")}
    for structure_id, identity in identities.items():
        _, standard_inchi, key = identity
        compound = compounds.get(key)
        if compound is None or compound[0] != identity:
            raise ValueError(f"Strict compound identity disagrees with the row index: {structure_id}")
        candidates["exact"][identity].add(structure_id)
        candidates["inchi"][standard_inchi].add(structure_id)
        candidates["connectivity"][key.split("-", 1)[0]].add(structure_id)
        candidates["cid"][compound[1]].add(structure_id)
    return candidates


def classify(smiles, cid, candidates):
    mol = parse_smiles(smiles)
    if mol is None or not mol.GetNumAtoms():
        return "missing_or_invalid_smiles", ""
    # Preserve the supplied form and quarantine salts and other mixtures.
    if len(Chem.GetMolFrags(mol)) > 1:
        return "multicomponent", ""
    identity = chemical_identity(mol)
    _, standard_inchi, key = identity
    if not key:
        return "unusable_standard_inchi", ""

    cid_hits = candidates["cid"].get(cid, set())
    if len(cid_hits) > 1:
        return "ambiguous_cid", ""
    exact = candidates["exact"].get(identity, set())
    if len(exact) > 1:
        return "ambiguous_exact", ""
    if exact:
        if not cid:
            return "missing_cid", ""
        if exact != cid_hits:
            return "discordant_cid", ""
        return "exact", next(iter(exact))

    for tier, value in (("inchi", standard_inchi), ("connectivity", key.split("-", 1)[0])):
        hits = candidates[tier].get(value, set())
        if len(hits) > 1:
            return f"ambiguous_{tier}", ""
        if hits:
            if cid_hits and cid_hits != hits:
                return "discordant_cid", ""
            return f"{tier}_only", ""
    return ("cid_only" if cid_hits else "no_development_match"), ""


def main(sm):
    expected_sids, expected_cids = sm.params.expected_sids, sm.params.expected_cids
    if (type(expected_sids) is not int or type(expected_cids) is not int
            or not 0 <= expected_cids <= expected_sids or not expected_sids):
        raise ValueError("Invalid expected numbers of unique assay SIDs and CIDs")
    links = []
    tags, sids, cids = set(), set(), set()
    with rdBase.BlockLogs():
        candidates = development_candidates(sm.input, sm.params.hashes)
        for result_tag, sid, cid, smiles in read_frozen_rows(
            sm.input.assay, sm.params.hashes["assay"], ASSAY_FIELDS, delimiter=","
        ):
            if result_tag in {"RESULT_TYPE", "RESULT_DESCR"}:
                continue
            if (not POSITIVE_ID.fullmatch(result_tag) or result_tag in tags
                    or not POSITIVE_ID.fullmatch(sid) or sid in sids
                    or (cid and not POSITIVE_ID.fullmatch(cid))):
                raise ValueError("Invalid assay result tag, SID or CID, or repeated result tag or SID")
            tags.add(result_tag)
            sids.add(sid)
            if cid:
                cids.add(cid)
            status, structure_id = classify(smiles, cid, candidates)
            links.append(dict(result_tag=result_tag, sid=sid, cid=cid, status=status,
                              structure_id=structure_id))

    if (len(sids), len(cids)) != (expected_sids, expected_cids):
        raise ValueError(f"Expected {expected_sids} SIDs and {expected_cids} CIDs; "
                         f"found {len(sids)} SIDs and {len(cids)} CIDs")
    counts = sorted(Counter(link["status"] for link in links).items())
    write_tsv(sm.output.links, LINK_FIELDS, links)
    write_tsv(sm.output.qc, ("status", "count"),
              (dict(status=status, count=count) for status, count in counts))
    logging.info("Audited %d SIDs and %d distinct CIDs; status counts: %s",
                 len(sids), len(cids), dict(counts))


with rule_log(snakemake.log[0]):
    main(snakemake)
