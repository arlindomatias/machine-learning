"""Build a pending-review, identity-only assay access gate."""

import io
import json
import logging
import runpy
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from rdkit import Chem, rdBase
from rdkit.Chem import inchi

SCRIPT_DIR = Path(snakemake.scriptdir if "snakemake" in globals() else __file__).resolve()
if "snakemake" not in globals():
    SCRIPT_DIR = SCRIPT_DIR.parent
sys.path[:0] = [str(SCRIPT_DIR.parent / folder) for folder in ("acquisition", "curation")]

from audit_expansion import components, duplicate_groups
from fetch_overlap_identities import CID_PATTERN, assay_rows, project_table, verified_bytes
from phase2_io import json_bytes, read_json, rule_log, write_json, write_tsv


REPRESENTATIONS = ("FS01", "FS04", "FS05", "FS07")
PAIR_FIELDS = ("result_tag", "sid", "cid")
INDEX_FIELDS = ("row_index", "structure_id", "isomeric_smiles", "inchi", "inchikey",
                "connectivity", "parent_id", "tautomer_parent_id", "tautomer_status",
                "scaffold_id", "related_form_group_id")
GROUP_FIELDS = ("parent_id", "tautomer_parent_id", "tautomer_status", "scaffold_id")
GATE_FIELDS = (*PAIR_FIELDS, "identity_source", "identity_status", "multicomponent",
               "tautomer_status", "legacy_exact", "component_id", "development_connected",
               "holdout_connected", "direct_holdout_relations", "disposition", "reasons")
QC_FIELDS = ("metric", "detail", "count")
OUTPUT_NAMES = {
    "gate": "overlap_gate.tsv", "candidates": "pending_review_candidates.tsv",
    "qc": "overlap_qc.tsv", "manifest": "gate_manifest.json",
}


def phase3_method(name, function):
    # The original Snakemake scripts have import-time path setup and guarded entry points.
    workflow = SimpleNamespace(scriptdir=str(SCRIPT_DIR))
    return runpy.run_path(str(SCRIPT_DIR / name), init_globals={"snakemake": workflow})[function]


def identity(smiles):
    params = Chem.SmilesParserParams()
    params.parseName = False
    params.allowCXSMILES = False
    mol = Chem.MolFromSmiles(smiles.strip(), params)
    if mol is None or not mol.GetNumAtoms():
        return None, False
    graph = Chem.MolToSmiles(mol, isomericSmiles=True)
    standard = inchi.MolToInchi(mol)
    key = inchi.InchiToInchiKey(standard) if standard.startswith("InChI=1S/") else ""
    return (graph, standard, key or ""), len(Chem.GetMolFrags(mol)) > 1


def confirmation(deposited, published, supplied):
    if deposited is None or not all(deposited):
        return "unresolved_deposit"
    if published is None or not all(published) or not all(supplied):
        return "unresolved_pubchem"
    if published[1:] != supplied:
        return "inconsistent_pubchem"
    return "confirmed" if deposited == published else "discordant_deposit_pubchem"


def acquisition_counts(receipt, entries, cids, settings):
    counts = Counter(row["origin"] for row in entries.values())
    expected = Counter(frozen_phase2=settings["expected_cached_cids"], pampa_overlap=settings["expected_new_cids"])
    if (entries.keys() != cids or any(str(row["identity"]["CID"]) != key or not row["responses"]
                                    for key, row in entries.items())
            or counts != expected
            or receipt["cached_cids"] != counts["frozen_phase2"] or receipt["new_cids"] != counts["pampa_overlap"]):
        raise ValueError("Identity manifest has incomplete or inconsistent CID coverage")


def table(sm, name, fields):
    content = verified_bytes(sm.input[name], sm.params.settings["hashes"][name])
    return list(project_table(content, fields))


def unique_mapping(rows):
    indexed = {row[0]: row[1:] for row in rows}
    if len(indexed) != len(rows) or "" in indexed:
        raise ValueError("Missing or repeated identifier in a frozen reference table")
    return indexed


def load_reference(sm):
    settings = sm.params.settings
    indexed = table(sm, "index", INDEX_FIELDS)
    offsets = [int(row[0]) for row in indexed]
    if offsets != list(range(len(indexed))) or len({row[1] for row in indexed}) != len(indexed):
        raise ValueError("Frozen feature index is not an ordered bijection")
    index = {row[1]: dict(zip(INDEX_FIELDS, row)) for row in indexed}
    dev = unique_mapping(table(sm, "development", ("structure_id", "row_index")))
    holdout = set(unique_mapping(table(sm, "holdout", ("structure_id",))))
    if (len(dev), len(holdout)) != (settings["expected_development"], settings["expected_holdout"]):
        raise ValueError("Frozen development or holdout coverage changed")
    strict = set(dev) | holdout
    if dev.keys() & holdout or not strict <= index.keys():
        raise ValueError("Development and holdout must be disjoint indexed structures")
    if any(index[s]["row_index"] != offset for s, (offset,) in dev.items()):
        raise ValueError("Development offset differs from the frozen feature index")
    members = defaultdict(set)
    for node, flag, key in table(sm, "membership", ("structure_id", "strict_primary", "compound_id")):
        if flag not in {"0", "1"}:
            raise ValueError("Invalid strict membership flag")
        if flag == "1":
            members[node].add(key)
    if members.keys() != strict or any(members[s] != {index[s]["inchikey"]} for s in strict):
        raise ValueError("Strict cohort membership does not reconcile to the split")
    compounds = unique_mapping(table(sm, "compounds", ("compound_id", "cid", "canonical_isomeric_smiles",
                                                        "inchi", "inchikey")))
    reference = {}
    for node in sorted(strict):
        row = index[node]
        expected = tuple(row[field] for field in ("isomeric_smiles", "inchi", "inchikey"))
        recorded = compounds.get(row["inchikey"])
        if (not all(expected) or recorded is None or not CID_PATTERN.fullmatch(recorded[0])
                or recorded[1:] != expected or identity(expected[0])[0] != expected
                or node != "structure-" + sha256(expected[0].encode()).hexdigest()
                or row["connectivity"] != expected[2].split("-", 1)[0] or not row["related_form_group_id"]):
            raise ValueError("Frozen reference identity or grouping fails parity")
        reference[node] = {**row, "cid": recorded[0]}
    return index, reference, set(dev), holdout


def load_confirmations(sm, cids):
    settings = sm.params.settings
    receipt = read_json(sm.input.receipt)
    path = Path(sm.params.snapshot) / "identity_manifest.json"
    manifest = json.loads(verified_bytes(path, receipt["manifest_sha256"]))
    if (receipt["snapshot"] != settings["snapshot"] or manifest["snapshot"] != settings["snapshot"]
            or manifest["schema"] != 1 or manifest["assay_sha256"] != settings["hashes"]["assay"]
            or manifest["phase2_manifest_sha256"] != settings["hashes"]["phase2_manifest"]
            or manifest["request"] != dict(settings["request"])):
        raise ValueError("Identity manifest does not match the assay and acquisition contract")
    entries = manifest["identities"]
    acquisition_counts(receipt, entries, cids, settings)
    return entries, receipt["manifest_sha256"]


def form_row(form, cid):
    graph, standard, key = form if form is not None else ("", "", "")
    return dict(isomeric_smiles=graph, inchi=standard, inchikey=key, connectivity=key.split("-", 1)[0],
                cid=cid, related_form_group_id="")


def assemble_assay(records, entries, legacy, development, reference):
    rows, nodes = {}, {}
    for tag, sid, cid, smiles in records:
        node = f"sid:{sid}"
        crosscheck = entries[cid]
        properties = crosscheck["identity"]
        deposited, mixture = identity(smiles)
        published, _ = identity(properties["SMILES"])
        status = confirmation(deposited, published, (properties["InChI"], properties["InChIKey"]))
        nodes[node] = form_row(deposited, cid)
        if published is not None and published != deposited:
            nodes[f"pubchem:{cid}"] = form_row(published, cid)
        legacy_status, legacy_node = legacy[(tag, sid, cid)]
        if legacy_status == "exact":
            if legacy_node not in development:
                raise ValueError("Accepted exact link is not a frozen development structure")
            expected = reference[legacy_node]
            if (cid != expected["cid"] or deposited !=
                    tuple(expected[k] for k in ("isomeric_smiles", "inchi", "inchikey"))):
                raise ValueError("Accepted exact linkage no longer matches the deposit")
        rows[node] = dict(result_tag=tag, sid=sid, cid=cid, identity_source=crosscheck["origin"],
                          identity_status=status, multicomponent=int(mixture),
                          legacy_exact=int(legacy_status == "exact"))
    return rows, nodes


def annotate_groups(nodes, group_structures, settings):
    inputs = {node: dict(structure_id=node, isomeric_smiles=row["isomeric_smiles"],
                         connectivity=row["connectivity"])
              for node, row in nodes.items() if row["isomeric_smiles"]}
    grouped = group_structures(inputs, settings)
    return {row["structure_id"]: {field: row[field] for field in GROUP_FIELDS} for row in grouped}


def verify_groups(reference, grouped):
    if any(reference[node][field] != grouped[node][field] for node in reference for field in GROUP_FIELDS):
        raise ValueError("Recomputed Phase 3 structural metadata differs from the frozen reference")


def vector_relation(frozen, fresh, offsets, index_size):
    if (frozen.ndim != 2 or fresh.ndim != 2 or frozen.shape != (index_size, fresh.shape[1])
            or frozen.dtype != fresh.dtype or not np.isfinite(fresh).all()
            or not np.array_equal(fresh[:len(offsets)], frozen[offsets])):
        raise ValueError("Recomputed strict vectors differ from the frozen matrix")
    return np.unique(fresh, axis=0, return_inverse=True)[1]


def build_relations(sm, nodes, reference, index_size, representation):
    fields = ("cid", "isomeric_smiles", "inchi", "inchikey", "connectivity", "parent_id",
              "tautomer_parent_id", "scaffold_id", "related_form_group_id")
    ordered = sorted(nodes)
    links = {field: duplicate_groups(ordered, (nodes[node].get(field, "") for node in ordered))
             for field in fields}
    with_graph = sorted(reference) + [node for node in ordered
                                      if node not in reference and nodes[node]["isomeric_smiles"]]
    mols = [Chem.MolFromSmiles(nodes[node]["isomeric_smiles"]) for node in with_graph]
    calculate = phase3_method("compute_feature_matrices.py", "calculate")
    fresh = calculate(mols, representation)
    offsets = [int(reference[node]["row_index"]) for node in sorted(reference)]
    for name in REPRESENTATIONS:
        content = verified_bytes(sm.input[name], sm.params.settings["hashes"][name])
        frozen = np.load(io.BytesIO(content), allow_pickle=False)
        links[f"{name}_vector"] = duplicate_groups(
            with_graph, vector_relation(frozen, fresh[name], offsets, index_size),
        )
    return links


def decide(rows, nodes, development, holdout, links):
    roots = components(set(nodes), links)
    components_by_root = defaultdict(list)
    for node, root in roots.items():
        components_by_root[root].append(node)
    names = {root: "component-" + sha256(json_bytes(sorted(members))).hexdigest()
             for root, members in components_by_root.items()}
    development_roots = {roots[node] for node in development}
    holdout_roots = {roots[node] for node in holdout}
    incomplete_holdout = any(nodes[node]["tautomer_status"] != "Completed" for node in holdout)
    incomplete_development = any(nodes[node]["tautomer_status"] != "Completed" for node in development)
    uncertain = {roots[node] for node in nodes.keys() - development - holdout
                 if nodes[node].get("tautomer_status") != "Completed"}
    uncertain.update(roots[node] for node, row in rows.items() if row["identity_status"] != "confirmed")
    direct = defaultdict(list)
    for relation, groups in sorted(links.items()):
        for group in groups:
            if group & holdout:
                for node in group & rows.keys():
                    direct[node].append(relation)

    candidates = []
    gate = []
    for node, row in rows.items():
        root = roots[node]
        reasons = []
        if root in holdout_roots:
            reasons.append("holdout_component")
        if root in uncertain:
            reasons.append("unresolved_assay_component")
        if row["multicomponent"]:
            reasons.append("multicomponent_deposit")
        if incomplete_holdout:
            reasons.append("incomplete_holdout_tautomers")
        if incomplete_development:
            reasons.append("incomplete_development_tautomers")
        if not reasons:
            candidates.append({field: row[field] for field in PAIR_FIELDS})
        gate.append({
            **row, "tautomer_status": nodes[node].get("tautomer_status", "not_processed"),
            "component_id": names[root], "development_connected": int(root in development_roots),
            "holdout_connected": int(root in holdout_roots), "direct_holdout_relations": ";".join(direct[node]),
            "disposition": "blocked" if reasons else "candidate_pending_review", "reasons": ";".join(reasons),
        })
    return gate, candidates, incomplete_holdout, incomplete_development


def run(sm):
    settings = sm.params.settings
    root = Path(sm.params.snapshot).resolve()
    if (root.name != settings["snapshot"] or settings["snapshot"] == settings["assay_snapshot"]
            or Path(sm.input.receipt).resolve() != root / "identity_receipt.json"
            or any(Path(sm.output[name]).resolve() != root / filename
                   for name, filename in OUTPUT_NAMES.items())):
        raise ValueError("Gate paths do not match the isolated overlap snapshot")
    if Path(sm.input.assay).resolve() != root.parent / settings["assay_snapshot"] / "raw" / "assay.csv":
        raise ValueError("Unexpected frozen assay path")
    if rdBase.rdkitVersion != settings["rdkit_version"] or np.__version__ != settings["numpy_version"]:
        raise ValueError("Unexpected RDKit or NumPy version")
    if not all(type(value) is int and 1000 <= value <= 4096 for value in settings["tautomer"].values()):
        raise ValueError("Tautomer settings exceed the documented finite limits")
    for name in ("legacy_linkage", "legacy_coverage", "linkage_lock", "features_settings"):
        verified_bytes(sm.input[name], settings["hashes"][name])
    records = assay_rows(sm.input.assay, settings)
    cids = {row[2] for row in records}
    old = table(sm, "legacy_links", (*PAIR_FIELDS, "status", "structure_id"))
    legacy = {row[:3]: row[3:] for row in old}
    if (len(old) != len(records) or legacy.keys() != {row[:3] for row in records}
            or sum(status == "exact" for status, _ in legacy.values()) != settings["expected_legacy_exact"]):
        raise ValueError("Accepted restricted audit differs from assay identifier coverage")
    entries, manifest_hash = load_confirmations(sm, cids)
    with rdBase.BlockLogs():
        index, reference, development, holdout = load_reference(sm)
        rows, assay = assemble_assay(records, entries, legacy, development, reference)
        group_structures = phase3_method("build_feature_cohorts.py", "group_structures")
        verify_groups(reference, annotate_groups(reference, group_structures, sm.params.features["grouping"]))
        nodes = {**reference, **assay}
        for node, fields in annotate_groups(nodes, group_structures, settings["tautomer"]).items():
            nodes[node] = {**nodes[node], **fields}
        links = build_relations(sm, nodes, reference, len(index), sm.params.features["representation"])
    gate, candidates, incomplete_holdout, incomplete_development = decide(
        rows, nodes, development, holdout, links,
    )
    qc = []
    for field in ("identity_source", "identity_status", "tautomer_status", "disposition"):
        for detail, count in sorted(Counter(row[field] for row in gate).items()):
            qc.append(dict(metric=field, detail=detail, count=count))
    reasons = Counter(reason for row in gate for reason in row["reasons"].split(";") if reason)
    qc.extend(dict(metric="block_reason", detail=reason, count=count) for reason, count in sorted(reasons.items()))
    for metric, subset in (
        ("holdout_connected", [row for row in gate if row["holdout_connected"]]),
        ("direct_holdout", [row for row in gate if row["direct_holdout_relations"]]),
        ("multicomponent", [row for row in gate if row["multicomponent"]]),
        ("legacy_exact_holdout_connected", [row for row in gate if row["legacy_exact"] and row["holdout_connected"]]),
        ("candidate_pending_review", candidates),
    ):
        qc.extend((dict(metric=metric, detail="SIDs", count=len(subset)),
                   dict(metric=metric, detail="CIDs", count=len({row["cid"] for row in subset}))))
    for partition, members in (("development", development), ("holdout", holdout)):
        count = sum(nodes[node]["tautomer_status"] != "Completed" for node in members)
        qc.append(dict(metric="incomplete_reference_tautomers", detail=partition, count=count))
    write_tsv(sm.output.gate, GATE_FIELDS, gate)
    write_tsv(sm.output.candidates, PAIR_FIELDS, candidates)
    write_tsv(sm.output.qc, QC_FIELDS, qc)
    outputs = {name: sha256(Path(sm.output[name]).read_bytes()).hexdigest()
               for name in ("gate", "candidates", "qc")}
    code = (
        SCRIPT_DIR / "pampa_overlap_gate.py", SCRIPT_DIR / "build_feature_cohorts.py",
        SCRIPT_DIR / "compute_feature_matrices.py",
        SCRIPT_DIR.parent / "acquisition" / "fetch_overlap_identities.py",
        SCRIPT_DIR.parent / "acquisition" / "phase2_io.py",
        SCRIPT_DIR.parent / "acquisition" / "pubchem_identity.py",
        SCRIPT_DIR.parent / "curation" / "audit_expansion.py",
    )
    write_json(sm.output.manifest, {
        "schema": 1, "snapshot": settings["snapshot"], "identity_manifest_sha256": manifest_hash,
        "frozen_input_sha256": dict(settings["hashes"]), "output_sha256": outputs,
        "code_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in code},
        "settings_sha256": sha256(json_bytes(dict(settings))).hexdigest(),
        "tautomer": dict(settings["tautomer"]), "rdkit_version": rdBase.rdkitVersion,
        "numpy_version": np.__version__, "assay_sids": len(gate), "assay_cids": len(cids),
        "candidate_sids": len(candidates), "review_status": "pending", "outcome_access": False,
        "incomplete_holdout_tautomers": incomplete_holdout,
        "incomplete_development_tautomers": incomplete_development,
    })
    logging.info("Evaluated %d SIDs; %d pending-review candidates; outcome access disabled",
                 len(gate), len(candidates))


if __name__ == "__main__":
    with rule_log(snakemake.log[0]):
        run(snakemake)
