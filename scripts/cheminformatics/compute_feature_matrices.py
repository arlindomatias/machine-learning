"""Generate and audit numeric RDKit feature matrices in frozen index order."""

import csv
import logging
import sys
from hashlib import file_digest, sha256
from pathlib import Path

import numpy as np
from rdkit import Chem, DataStructs, rdBase
from rdkit.Chem import Crippen, Descriptors, Lipinski, MACCSkeys, rdFingerprintGenerator, rdMolDescriptors

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, staged_file, write_tsv


FLOAT_DTYPE = np.dtype("<f8")
BIT_DTYPE = np.dtype("u1")
DESCRIPTORS = {
    "MolWt": (Descriptors.MolWt, "Da", "Average molecular weight, including implicit hydrogens."),
    "MolLogP": (Crippen.MolLogP, "dimensionless", "Wildman-Crippen calculated octanol/water logP."),
    "TPSA": (rdMolDescriptors.CalcTPSA, "angstrom^2", "Ertl topological polar surface area; N and O only."),
    "NumHDonors": (Lipinski.NumHDonors, "count", "Lipinski hydrogen-bond donors."),
    "NumHAcceptors": (Lipinski.NumHAcceptors, "count", "Lipinski hydrogen-bond acceptors."),
    "NumRotatableBonds": (
        lambda mol: rdMolDescriptors.CalcNumRotatableBonds(
            mol, rdMolDescriptors.NumRotatableBondsOptions.Strict
        ),
        "count", "Rotatable bonds under RDKit's Strict definition.",
    ),
    "FormalCharge": (Chem.GetFormalCharge, "elementary_charge", "Sum of atomic formal charges."),
    "NumAromaticRings": (Lipinski.NumAromaticRings, "count", "Aromatic rings in RDKit ring perception."),
    "RingCount": (Lipinski.RingCount, "count", "Total rings in RDKit ring perception."),
    "FractionCSP3": (Lipinski.FractionCSP3, "fraction", "Fraction of carbon atoms with sp3 hybridization."),
    "MolMR": (Crippen.MolMR, "cm^3/mol", "Wildman-Crippen calculated molar refractivity."),
    "HeavyAtomCount": (Lipinski.HeavyAtomCount, "count", "Atoms other than hydrogen."),
}
DICTIONARY_FIELDS = (
    "feature_set", "column_index", "feature_name", "dtype", "unit", "definition", "parameters",
)
QC_FIELDS = (
    "feature_set", "file", "rows", "columns", "dtype", "nonfinite_values", "zero_rows",
    "unique_feature_rows", "duplicate_feature_rows", "duplicate_feature_groups",
    "sha256", "row_index_sha256", "dictionary_sha256", "rdkit_version", "numpy_version",
)


def load_structures(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not {"row_index", "structure_id", "isomeric_smiles"} <= set(fields):
            raise ValueError("Invalid feature row index schema")
        structures = []
        identifiers = set()
        for position, row in enumerate(reader):
            if (None in row or None in row.values() or row["row_index"] != str(position)
                    or row["structure_id"] in identifiers):
                raise ValueError(f"Invalid or duplicated feature row index at position {position}")
            smiles = row["isomeric_smiles"]
            mol = Chem.MolFromSmiles(smiles)
            expected_id = f"structure-{sha256(smiles.encode('utf-8')).hexdigest()}"
            if (mol is None or not mol.GetNumAtoms() or row["structure_id"] != expected_id
                    or Chem.MolToSmiles(mol, isomericSmiles=True) != smiles):
                raise ValueError(f"Feature row {position} does not identify a valid, exact canonical graph")
            identifiers.add(row["structure_id"])
            structures.append(mol)
        return structures


def calculate(structures, settings):
    names = settings["descriptors"]
    if not names or len(set(names)) != len(names) or not set(names) <= DESCRIPTORS.keys():
        raise ValueError("Descriptor configuration includes missing, repeated or unsupported descriptors")
    maccs_bits = settings["maccs_bits"]
    morgan = settings["morgan"]
    generator = rdFingerprintGenerator.GetMorganGenerator(
        radius=morgan["radius"], fpSize=morgan["n_bits"], includeChirality=morgan["include_chirality"],
    )
    descriptors = np.empty((len(structures), len(names)), dtype=FLOAT_DTYPE)
    keys = np.zeros((len(structures), maccs_bits), dtype=BIT_DTYPE)
    fingerprints = np.zeros((len(structures), morgan["n_bits"]), dtype=BIT_DTYPE)
    descriptor_functions = [DESCRIPTORS[name][0] for name in names]
    for index, mol in enumerate(structures):
        descriptors[index] = [function(mol) for function in descriptor_functions]
        maccs = MACCSkeys.GenMACCSKeys(mol)
        if maccs.GetNumBits() != maccs_bits:
            raise ValueError("Configured MACCS dimension differs from the standard RDKit bit vector")
        DataStructs.ConvertToNumpyArray(maccs, keys[index])
        DataStructs.ConvertToNumpyArray(generator.GetFingerprint(mol), fingerprints[index])

    if np.any(keys[:, 0]) or np.any(keys > 1) or np.any(fingerprints > 1):
        raise ValueError("Fingerprint bits or the reserved MACCS bit 0 violate the feature contract")
    return {
        "FS01": descriptors,
        "FS04": keys,
        "FS05": fingerprints,
        "FS07": np.concatenate((descriptors, fingerprints), axis=1, dtype=FLOAT_DTYPE),
    }


def build_dictionary(settings, matrices):
    morgan = settings["morgan"]
    morgan_params = (
        f"radius={morgan['radius']};n_bits={morgan['n_bits']};"
        f"include_chirality={str(morgan['include_chirality']).lower()};bond_types=true;count_simulation=false"
    )
    physicochemical = [
        (name, DESCRIPTORS[name][1], DESCRIPTORS[name][2], "RDKit")
        for name in settings["descriptors"]
    ]
    maccs = [
        (f"MACCS_{bit:03d}", "bit",
         "Reserved by RDKit; constant zero." if bit == 0 else "Presence of the corresponding RDKit MACCS key.",
         "RDKit GenMACCSKeys; retains bit 0")
        for bit in range(settings["maccs_bits"])
    ]
    morgan_bits = [
        (f"Morgan_{bit:04d}", "bit", "Presence of an atom environment hashed to this bit.", morgan_params)
        for bit in range(morgan["n_bits"])
    ]
    columns = {"FS01": physicochemical, "FS04": maccs, "FS05": morgan_bits, "FS07": physicochemical + morgan_bits}
    dictionary = []
    for name, matrix in matrices.items():
        if len(columns[name]) != matrix.shape[1]:
            raise ValueError(f"Feature dictionary and matrix dimensions differ for {name}")
        for index, (feature, unit, definition, parameters) in enumerate(columns[name]):
            dictionary.append(dict(feature_set=name, column_index=index, feature_name=feature,
                                   dtype=matrix.dtype.str, unit=unit, definition=definition,
                                   parameters=parameters))
    return dictionary


def checksum(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def run(workflow):
    settings = workflow.params.representation
    structures = load_structures(workflow.input.index)
    if not structures:
        raise ValueError("No eligible structures in the feature index")
    matrices = calculate(structures, settings)
    dictionary = build_dictionary(settings, matrices)
    nonfinite = {name: matrix.size - np.count_nonzero(np.isfinite(matrix))
                 for name, matrix in matrices.items()}
    if any(nonfinite.values()):
        raise ValueError(f"Feature matrices contain nonfinite values: {nonfinite}")

    write_tsv(workflow.output.dictionary, DICTIONARY_FIELDS, dictionary)
    index_digest = checksum(workflow.input.index)
    dictionary_digest = checksum(workflow.output.dictionary)
    qc = []
    for name, matrix in matrices.items():
        path = Path(workflow.output[name])
        with staged_file(path) as staged:
            with staged.open("wb") as stream:
                np.save(stream, matrix, allow_pickle=False)
            digest = checksum(staged)
            staged.replace(path)
        _, counts = np.unique(matrix, axis=0, return_counts=True)
        qc.append(dict(
            feature_set=name, file=path.name, rows=matrix.shape[0], columns=matrix.shape[1],
            dtype=matrix.dtype.str, nonfinite_values=nonfinite[name],
            zero_rows=int(np.count_nonzero(~np.any(matrix, axis=1))),
            unique_feature_rows=counts.size, duplicate_feature_rows=matrix.shape[0] - counts.size,
            duplicate_feature_groups=int(np.count_nonzero(counts > 1)),
            sha256=digest, row_index_sha256=index_digest, dictionary_sha256=dictionary_digest,
            rdkit_version=rdBase.rdkitVersion, numpy_version=np.__version__,
        ))
    write_tsv(workflow.output.qc, QC_FIELDS, qc)
    logging.info("Generated four feature matrices for %d ordered structure rows", len(structures))


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
