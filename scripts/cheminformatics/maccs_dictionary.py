"""Describe and audit all columns of RDKit MACCS keys on strict development.

Definitions are read from the installed RDKit's public MACCSkeys.smartsPatts
table. A SMARTS bit is set when the number of unique matches exceeds its
threshold. Non-SMARTS bits have blank thresholds and explicit explanations.
Each definition is checked against GenMACCSKeys and the corresponding frozen
FS04 values before the dictionary is published. Counts are numbers of distinct
development structures with the bit on.
"""

import csv
import logging
import sys
from hashlib import file_digest, sha256
from pathlib import Path

import numpy as np
from rdkit import Chem, DataStructs, rdBase
from rdkit.Chem import MACCSkeys


N_BITS = 167
FIELDS = ("bit", "definition", "threshold", "n_structures", "status")
SPECIAL_KEYS = {
    0: ("Reserved by RDKit to align bit indices with key numbers; always off.", "reserved"),
    1: ("Isotope key is not implemented by RDKit; always off.", "unimplemented"),
    125: ("More than one RDKit-perceived ring whose bonds are all aromatic.", "manual"),
    166: ("More than one connected molecular fragment.", "manual"),
}


def verify_inputs(workflow):
    frozen = workflow.params.frozen
    expected = {
        "development": frozen["development"],
        "index": frozen["index"],
        "matrix": frozen["matrices"]["FS04"],
    }
    for name, digest in expected.items():
        with Path(getattr(workflow.input, name)).open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"SHA-256 mismatch for input {name}")
        logging.info("Verified %s SHA-256: %s", name, actual)


def read_columns(path, columns):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        header = next(reader, [])
        if len(header) != len(set(header)) or not set(columns) <= set(header):
            raise ValueError(f"Invalid TSV header: {Path(path).name}")
        positions = [header.index(name) for name in columns]
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Invalid TSV row width: {Path(path).name}:{reader.line_num}")
            yield tuple(row[position] for position in positions)


def development_structures(development_path, index_path):
    development = {}
    identifiers = set()
    for row_index, structure_id in read_columns(development_path, ("row_index", "structure_id")):
        offset = int(row_index)
        if offset < 0 or offset in development or not structure_id or structure_id in identifiers:
            raise ValueError("Invalid or repeated development row offset or structure ID")
        development[offset] = structure_id
        identifiers.add(structure_id)
    if not development:
        raise ValueError("No development structures")

    structures = {}
    n_index = 0
    index_columns = ("row_index", "structure_id", "isomeric_smiles")
    for offset, (row_index, structure_id, smiles) in enumerate(read_columns(index_path, index_columns)):
        n_index += 1
        if row_index != str(offset):
            raise ValueError(f"Feature index is out of matrix order at row {offset}")
        if offset not in development:
            continue
        expected_id = f"structure-{sha256(smiles.encode('utf-8')).hexdigest()}"
        if structure_id != development[offset] or structure_id != expected_id:
            raise ValueError(f"Development and feature identities disagree at row {offset}")
        structures[offset] = smiles
    if structures.keys() != development.keys():
        raise ValueError("Development row offsets are missing from the feature index")
    return structures, n_index


def compile_keys():
    patterns = MACCSkeys.smartsPatts
    placeholders = {bit for bit, (smarts, _) in patterns.items() if smarts == "?"}
    if set(patterns) != set(range(1, N_BITS)) or placeholders != set(SPECIAL_KEYS) - {0}:
        raise ValueError("Unexpected RDKit MACCS key table layout")

    dictionary = []
    queries = {}
    for bit in range(N_BITS):
        if bit in SPECIAL_KEYS:
            definition, status = SPECIAL_KEYS[bit]
            threshold = None
        else:
            definition, threshold = patterns[bit]
            query = Chem.MolFromSmarts(definition)
            if query is None or not query.GetNumAtoms() or type(threshold) is not int or threshold < 0:
                raise ValueError(f"Invalid RDKit SMARTS or match threshold for MACCS bit {bit}")
            queries[bit] = (query, threshold)
            status = "smarts"
        dictionary.append(dict(bit=bit, definition=definition, threshold=threshold, status=status))
    return dictionary, queries


def evaluate_keys(mol, queries):
    bits = np.zeros(N_BITS, dtype=np.uint8)
    for bit, (query, threshold) in queries.items():
        if threshold == 0:
            bits[bit] = mol.HasSubstructMatch(query)
        else:
            bits[bit] = len(mol.GetSubstructMatches(query, uniquify=True)) > threshold

    aromatic_rings = sum(
        all(mol.GetBondWithIdx(bond).GetIsAromatic() for bond in ring)
        for ring in mol.GetRingInfo().BondRings()
    )
    bits[125] = aromatic_rings > 1
    bits[166] = len(Chem.GetMolFrags(mol)) > 1
    return bits


def audit_dictionary(workflow):
    verify_inputs(workflow)
    structures, n_index = development_structures(workflow.input.development, workflow.input.index)
    matrix = np.load(workflow.input.matrix, mmap_mode="r", allow_pickle=False)
    if matrix.shape != (n_index, N_BITS) or matrix.dtype != np.uint8:
        raise ValueError("FS04 must be a uint8 matrix with one row per index entry and 167 columns")

    logging.info("RDKit %s; NumPy %s; definitions from MACCSkeys.smartsPatts", rdBase.rdkitVersion, np.__version__)
    dictionary, queries = compile_keys()
    frozen_rows = matrix[list(structures)]
    counts = np.zeros(N_BITS, dtype=np.int64)
    generated = np.empty(N_BITS, dtype=np.uint8)
    for (offset, smiles), frozen_row in zip(structures.items(), frozen_rows, strict=True):
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or not mol.GetNumAtoms() or Chem.MolToSmiles(mol, isomericSmiles=True) != smiles:
            raise ValueError(f"Invalid or noncanonical development SMILES at row {offset}")
        fingerprint = MACCSkeys.GenMACCSKeys(mol)
        if fingerprint.GetNumBits() != N_BITS:
            raise ValueError("Unexpected RDKit MACCS fingerprint width")
        DataStructs.ConvertToNumpyArray(fingerprint, generated)
        for source, expected in (("frozen FS04", frozen_row), ("dictionary definitions", evaluate_keys(mol, queries))):
            mismatch = np.flatnonzero(generated != expected)
            if mismatch.size:
                raise ValueError(f"RDKit MACCS disagrees with {source} at row {offset}, bits {mismatch.tolist()}")
        counts += generated

    if not np.array_equal(counts, np.count_nonzero(frozen_rows, axis=0)):
        raise ValueError("MACCS per-bit counts disagree with frozen FS04 development counts")
    for row, count in zip(dictionary, counts, strict=True):
        row["n_structures"] = int(count)
    logging.info("Verified all %d MACCS columns and counts on %d strict development structures",
                 N_BITS, len(structures))
    return dictionary


if __name__ == "__main__":
    sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
    from phase2_io import rule_log, write_tsv

    with rule_log(snakemake.log[0]):
        write_tsv(snakemake.output.dictionary, FIELDS, audit_dictionary(snakemake))
