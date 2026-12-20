"""Audit folding of the frozen Morgan features on strict development structures.

The sparse 32-bit identifiers are RDKit hashes, so even before modulo folding
an identifier need not identify a unique chemical environment. Environment rows
are split by observed radius; the same identifier can contribute to more than
one radius row. An occurrence is one RDKit center/radius assignment; repeated
occurrences of the same identifier do not count as a within-structure collision.
SHAP belongs to the folded binary bit, with no allocation to identifiers or
occurrences.

The examples are illustrative RDKit fragment SMILES. Atom map :1 marks the
center, including for radius zero. The selected bonds are exactly those from
FindAtomEnvironmentOfRadiusN at the displayed radius. Prefer an example at the
observed radius; when the environment would expose all atoms of a molecule, use
the largest smaller radius that omits atoms instead. Ties use the first example
in matrix row order, then atom index. A singleton gets a center-only wildcard
and a blank example radius. The fragment may omit context needed to distinguish
invariants or stereo and is not necessarily a standalone valid molecule.
"""

import csv
import logging
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import file_digest, sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from rdkit import Chem, rdBase
from rdkit.Chem import rdFingerprintGenerator


BIT_FIELDS = (
    "bit", "feature", "mean_abs_shap", "n_structures", "n_identifiers",
    "n_multi_identifier_structures",
)
ENVIRONMENT_FIELDS = (
    "bit", "identifier", "radius", "n_structures", "n_occurrences",
    "example_fragment", "example_radius",
)


@dataclass
class Environment:
    n_structures: int = 0
    n_occurrences: int = 0
    example_radius: int = -1
    example_fragment: str = "[*:1]"


def verify_inputs(sm):
    frozen = sm.params.frozen
    expected = {
        "development": frozen["development"],
        "index": frozen["index"],
        "matrix": frozen["matrices"]["FS05"],
        "combined": frozen["matrices"]["FS07"],
        "shap": sm.params.settings["shap_sha256"],
    }
    for name, digest in expected.items():
        with Path(getattr(sm.input, name)).open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"SHA-256 mismatch for input {name}")
        logging.info("Verified %s SHA-256: %s", name, actual)


def read_tsv(path, columns):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not set(columns) <= set(fields):
            raise ValueError(f"Invalid TSV header: {Path(path).name}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Invalid TSV row width: {Path(path).name}:{reader.line_num}")
            yield row


def development_structures(development_path, index_path):
    """Join through both keys; keep only development SMILES for RDKit."""
    development = {}
    seen_ids = set()
    for row in read_tsv(development_path, ("row_index", "structure_id")):
        offset = int(row["row_index"])
        structure_id = row["structure_id"]
        if offset < 0 or offset in development or not structure_id or structure_id in seen_ids:
            raise ValueError("Invalid or repeated development row offset or structure ID")
        development[offset] = structure_id
        seen_ids.add(structure_id)
    if not development:
        raise ValueError("No development structures")

    structures = {}
    n_index = 0
    for offset, row in enumerate(read_tsv(index_path, ("row_index", "structure_id", "isomeric_smiles"))):
        n_index += 1
        if row["row_index"] != str(offset):
            raise ValueError(f"Feature index is out of matrix order at row {offset}")
        if offset not in development:
            continue
        smiles = row["isomeric_smiles"]
        expected_id = "structure-" + sha256(smiles.encode("utf-8")).hexdigest()
        if row["structure_id"] != development[offset] or row["structure_id"] != expected_id:
            raise ValueError(f"Development and feature identities do not agree at row {offset}")
        structures[offset] = smiles
    if structures.keys() != development.keys():
        raise ValueError("Development row offsets are missing from the feature index")
    return structures, n_index


def read_shap(path, features):
    scores = {}
    seen = set()
    expected = set(features)
    for row in read_tsv(path, ("feature", "mean_abs_shap")):
        name = row["feature"]
        if not name or name in seen:
            raise ValueError("Missing or duplicated SHAP feature name")
        seen.add(name)
        if name in expected:
            score = float(row["mean_abs_shap"])
            if not isfinite(score) or score < 0:
                raise ValueError(f"Invalid mean_abs_shap for {name}")
            scores[name] = score
        elif name.startswith("Morgan_"):
            raise ValueError(f"Unexpected SHAP Morgan feature: {name}")
    if scores.keys() != expected:
        raise ValueError("SHAP table does not cover every Morgan feature")
    return [scores[name] for name in features], len(seen)


def mapped_fingerprint(mol, generator, sparse_output, folded_output, n_bits, radius, offset):
    counts = generator.GetSparseCountFingerprint(mol, additionalOutput=sparse_output).GetNonzeroElements()
    sparse = sparse_output.GetBitInfoMap()
    fingerprint = generator.GetFingerprintAsNumPy(mol, additionalOutput=folded_output)
    folded_info = folded_output.GetBitInfoMap()
    if sparse.keys() != counts.keys() or set(np.flatnonzero(fingerprint)) != folded_info.keys():
        raise ValueError(f"RDKit fingerprint and additional output disagree at row {offset}")

    folded_counts = defaultdict(Counter)
    for identifier, occurrences in sparse.items():
        if not 0 <= identifier < 2**32 or counts[identifier] != len(occurrences):
            raise ValueError(f"Invalid sparse Morgan identifier or count at row {offset}")
        if any(not (0 <= atom < mol.GetNumAtoms() and 0 <= shell <= radius) for atom, shell in occurrences):
            raise ValueError(f"Invalid Morgan center or radius at row {offset}")
        folded_counts[identifier % n_bits].update(occurrences)
    folded = {bit: Counter(occurrences) for bit, occurrences in folded_info.items()}
    if folded_counts != folded:
        raise ValueError(f"Modulo folding does not match RDKit center/radius assignments at row {offset}")
    return fingerprint, sparse


def update_example(environment, mol, center, radius):
    for example_radius in range(radius, environment.example_radius, -1):
        bonds = list(Chem.FindAtomEnvironmentOfRadiusN(
            mol, example_radius, center, useHs=True, enforceSize=False,
        ))
        atoms = {center}
        for bond_index in bonds:
            bond = mol.GetBondWithIdx(bond_index)
            atoms.update((bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()))
        if len(atoms) < mol.GetNumAtoms():
            example = Chem.Mol(mol)
            for atom_index in atoms:
                example.GetAtomWithIdx(atom_index).SetAtomMapNum(int(atom_index == center))
            environment.example_fragment = Chem.MolFragmentToSmiles(
                example, sorted(atoms), bondsToUse=bonds, allHsExplicit=True,
            )
            environment.example_radius = example_radius
            break


def summarize(structures, matrix, combined, morgan, selected_bits):
    n_bits, radius = morgan["n_bits"], morgan["radius"]
    generator = rdFingerprintGenerator.GetMorganGenerator(
        radius=radius, fpSize=n_bits, includeChirality=morgan["include_chirality"],
    )
    sparse_output = rdFingerprintGenerator.AdditionalOutput()
    sparse_output.AllocateBitInfoMap()
    folded_output = rdFingerprintGenerator.AdditionalOutput()
    folded_output.AllocateBitInfoMap()

    n_structures = [0] * n_bits
    identifiers = [set() for _ in range(n_bits)]
    n_multi = [0] * n_bits
    environments = defaultdict(Environment)
    for offset, smiles in structures.items():
        with rdBase.BlockLogs():
            mol = Chem.MolFromSmiles(smiles)
        if mol is None or not mol.GetNumAtoms() or Chem.MolToSmiles(mol, isomericSmiles=True) != smiles:
            raise ValueError(f"Invalid or noncanonical development SMILES at row {offset}")
        fingerprint, sparse = mapped_fingerprint(
            mol, generator, sparse_output, folded_output, n_bits, radius, offset,
        )
        if not np.array_equal(fingerprint, matrix[offset]):
            raise ValueError(f"Regenerated Morgan fingerprint differs from FS05 at row {offset}")
        if not np.array_equal(fingerprint, combined[offset, -n_bits:]):
            raise ValueError(f"Regenerated Morgan fingerprint differs from FS07 tail at row {offset}")

        per_bit = Counter()
        for identifier, occurrences in sparse.items():
            bit = identifier % n_bits
            per_bit[bit] += 1
            identifiers[bit].add(identifier)
            if bit in selected_bits:
                centers = defaultdict(list)
                for center, shell in occurrences:
                    centers[shell].append(center)
                for shell, atom_indices in centers.items():
                    environment = environments[bit, identifier, shell]
                    environment.n_structures += 1
                    environment.n_occurrences += len(atom_indices)
                    for center in sorted(atom_indices):
                        update_example(environment, mol, center, shell)
        for bit, count in per_bit.items():
            n_structures[bit] += 1
            n_multi[bit] += int(count > 1)
    return n_structures, identifiers, n_multi, environments


def write_tables(tables):
    """Stage both TSVs before replacing either destination."""
    with ExitStack() as stack:
        staged = []
        for output, fields, rows in tables:
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            directory = stack.enter_context(TemporaryDirectory(prefix=f".{path.name}.", dir=path.parent))
            temporary = Path(directory) / path.name
            with temporary.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                writer.writerow(fields)
                writer.writerows(rows)
            staged.append((temporary, path))
        for temporary, path in staged:
            temporary.replace(path)


def run(sm):
    verify_inputs(sm)
    morgan = sm.params.morgan
    n_bits, radius = morgan["n_bits"], morgan["radius"]
    top_bits = sm.params.settings["top_bits"]
    if not 1 <= top_bits <= n_bits or radius < 0 or morgan["include_chirality"] is not True:
        raise ValueError("Invalid bit count, radius or chirality setting for Morgan audit")
    features = [f"Morgan_{bit:04d}" for bit in range(n_bits)]
    scores, n_features = read_shap(sm.input.shap, features)
    ranked = sorted(range(n_bits), key=lambda bit: (-scores[bit], bit))[:top_bits]

    structures, n_index = development_structures(sm.input.development, sm.input.index)
    matrix = np.load(sm.input.matrix, mmap_mode="r", allow_pickle=False)
    combined = np.load(sm.input.combined, mmap_mode="r", allow_pickle=False)
    if matrix.shape != (n_index, n_bits) or matrix.dtype.kind not in "biuf":
        raise ValueError("FS05 dimensions or dtype do not match the feature index and Morgan config")
    if n_features <= n_bits or combined.shape != (n_index, n_features) or combined.dtype.kind not in "biuf":
        raise ValueError("FS07 dimensions or dtype do not match the feature index and SHAP table")

    logging.info("RDKit %s; NumPy %s; Morgan radius %d, %d bits, chirality enabled",
                 rdBase.rdkitVersion, np.__version__, radius, n_bits)
    n_structures, identifiers, n_multi, environments = summarize(
        structures, matrix, combined, morgan, set(ranked),
    )
    bit_rows = (
        (bit, features[bit], scores[bit], n_structures[bit], len(identifiers[bit]), n_multi[bit])
        for bit in range(n_bits)
    )
    rank = {bit: position for position, bit in enumerate(ranked)}
    environment_rows = (
        (bit, identifier, shell, summary.n_structures, summary.n_occurrences, summary.example_fragment,
         summary.example_radius if summary.example_radius >= 0 else "")
        for (bit, identifier, shell), summary in sorted(
            environments.items(), key=lambda item: (rank[item[0][0]], item[0][1], item[0][2]),
        )
    )
    write_tables((
        (sm.output.bits, BIT_FIELDS, bit_rows),
        (sm.output.environments, ENVIRONMENT_FIELDS, environment_rows),
    ))
    logging.info("Verified %d strict development rows against FS05 and FS07 and mapped %d environment rows",
                 len(structures), len(environments))
    logging.info("Top %d bits by mean absolute SHAP (ties by bit): %s", top_bits, ranked)


if __name__ == "__main__":
    log = Path(snakemake.log[0])
    log.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log, filemode="w", level=logging.INFO)
    try:
        run(snakemake)
    except Exception:
        logging.exception("Morgan environment audit failed")
        raise
