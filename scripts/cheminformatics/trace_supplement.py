"""Trace a frozen development reference cohort to exact supplement structures."""

import csv
import io
import logging
import re
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from rdkit import Chem, rdBase
from rdkit.Chem import inchi

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, write_tsv


LINK_FIELDS = ("structure_id", "status", "supplement_id", "name", "tissue", "reference")
KEY_PATTERN = re.compile(r"[A-Z]{14}-[A-Z]{10}-[A-Z]")
SMILES_PARSER = Chem.SmilesParserParams()
SMILES_PARSER.parseName = False
SMILES_PARSER.allowCXSMILES = False


def verify_bytes(content, expected_hash, label):
    if sha256(content).hexdigest() != expected_hash:
        raise ValueError(f"SHA-256 mismatch: {label}")
    return content


def read_input(path, expected_hash):
    return verify_bytes(Path(path).read_bytes(), expected_hash, path)


def project_tsv(content, fields, label):
    reader = csv.reader(io.StringIO(content.decode("utf-8"), newline=""),
                        delimiter="\t", strict=True)
    header = next(reader, [])
    if len(header) != len(set(header)) or not set(fields) <= set(header):
        raise ValueError(f"Unexpected TSV header: {label}")
    positions = [header.index(field) for field in fields]
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f"Incorrect field count: {label}:{reader.line_num}")
        yield tuple(row[position] for position in positions)


def chemical_identity(smiles):
    mol = Chem.MolFromSmiles(smiles.strip(), SMILES_PARSER)
    if mol is None or not mol.GetNumAtoms():
        return "", "", ""
    graph = Chem.MolToSmiles(mol, isomericSmiles=True)
    standard_inchi = inchi.MolToInchi(mol)
    key = inchi.InchiToInchiKey(standard_inchi) if standard_inchi.startswith("InChI=1S/") else ""
    return graph, standard_inchi, key or ""


def development_ids(content, token, expected):
    fields = ("structure_id", "status", "categorical_refs", "numerical_refs")
    selected = set()
    for structure_id, status, categorical_refs, numerical_refs in project_tsv(content, fields, "audit"):
        if status != "equal" or categorical_refs != token or numerical_refs != token:
            continue
        if not structure_id or structure_id in selected:
            raise ValueError("Missing or repeated selected development structure ID")
        selected.add(structure_id)
    if len(selected) != expected:
        raise ValueError(f"Expected {expected} eligible development structures; found {len(selected)}")
    return selected


def supplement_rows(archive_bytes, member, member_hash):
    if not member or PurePosixPath(member).name != member:
        raise ValueError("The configured supplement member must be a basename")
    with ZipFile(io.BytesIO(archive_bytes)) as archive:
        matches = [item for item in archive.infolist()
                   if not item.is_dir() and PurePosixPath(item.filename).name == member]
        if len(matches) != 1:
            raise ValueError(f"Expected one ZIP member named {member}; found {len(matches)}")
        content = verify_bytes(archive.read(matches[0]), member_hash, member)

    seen = set()
    for supplement_id, smiles, name, tissue, ref in project_tsv(
        content, ("N", "Structure", "Name", "tissue", "Ref"), member
    ):
        if not supplement_id.strip() or supplement_id in seen:
            raise ValueError("Missing or repeated supplement row ID")
        seen.add(supplement_id)
        yield chemical_identity(smiles), (supplement_id, name, tissue, ref)


def trace_links(selected, index_bytes, supplement):
    by_graph = defaultdict(list)
    inchis = set()
    connectivity_keys = set()
    for identity, metadata in supplement:
        graph, standard_inchi, key = identity
        if graph:
            by_graph[graph].append((identity, metadata))
        if KEY_PATTERN.fullmatch(key):
            inchis.add(standard_inchi)
            connectivity_keys.add(key.split("-", 1)[0])

    indexed = {}
    fields = ("structure_id", "isomeric_smiles", "inchi", "inchikey")
    for structure_id, smiles, standard_inchi, key in project_tsv(index_bytes, fields, "row index"):
        if structure_id not in selected:
            continue
        if structure_id in indexed:
            raise ValueError("Repeated selected structure ID in the row index")
        indexed[structure_id] = (smiles, standard_inchi, key)

    for structure_id in sorted(selected):
        metadata = ("", "", "", "")
        frozen = indexed.get(structure_id)
        if frozen is None:
            status = "missing_row_index"
        else:
            graph, standard_inchi, key = chemical_identity(frozen[0])
            if not graph or not KEY_PATTERN.fullmatch(key) or (graph, standard_inchi, key) != frozen:
                status = "invalid_row_index_identity"
            else:
                exact = [row for identity, row in by_graph.get(graph, ()) if identity == frozen]
                if len(exact) > 1:
                    status = "ambiguous_exact"
                elif exact:
                    status, metadata = "exact", exact[0]
                elif graph in by_graph:
                    status = "discordant_supplement_identifiers"
                elif standard_inchi in inchis:
                    status = "inchi_only"
                elif key.split("-", 1)[0] in connectivity_keys:
                    status = "connectivity_only"
                else:
                    status = "no_supplement_match"
        yield dict(zip(LINK_FIELDS, (structure_id, status, *metadata)))


def main(workflow):
    settings = workflow.params.settings
    audit = read_input(workflow.input.audit, settings["audit"])
    index = read_input(workflow.input.index, settings["index"])
    archive = read_input(workflow.input.archive, settings["archive"])
    selected = development_ids(audit, settings["token"], settings["expected"])
    with rdBase.BlockLogs():
        supplement = supplement_rows(archive, settings["member"], settings["member_sha256"])
        links = list(trace_links(selected, index, supplement))

    counts = Counter(link["status"] for link in links)
    write_tsv(workflow.output.links, LINK_FIELDS, links)
    write_tsv(workflow.output.qc, ("status", "count"),
              ({"status": status, "count": count} for status, count in sorted(counts.items())))
    logging.info("Traced %d development structures: %s", len(links), dict(sorted(counts.items())))


with rule_log(snakemake.log[0]):
    main(snakemake)
