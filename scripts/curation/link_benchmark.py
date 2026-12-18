"""Link a curated classification benchmark to exact PubChem structures."""

import logging
import os
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from rdkit import Chem, rdBase
from rdkit.Chem import inchi

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import missing, query_identity, read_benchmark, read_json, rule_log, write_tsv
from pubchem_identity import PROPERTIES, read_response


COMPOUND_FIELDS = (
    "compound_id", "cid", "inchi", "inchikey", "smiles", "canonical_isomeric_smiles",
    "structure_status", "identity_rule_version", "pubchem_snapshot", "rdkit_version",
)
EVIDENCE_FIELDS = (
    "source", "source_version", "source_record_id", "source_line_end", "endpoint",
    "evidence_type", "published_class", "source_group", "cohort_role", "reference_as_reported",
    "source_comments", "reported_name", "reported_cid", "reported_inchi", "reported_smiles",
    "aggregate_logbb_as_reported", "source_threshold_as_reported", "measurement_status",
    "assay_metadata_status", "identity_rule_version", "linkage_status", "match_method",
    "linkage_reason", "query_type", "query_value", "pubchem_request_id", "candidate_cids",
    "candidate_inchikey", "compound_id",
)
QC_FIELDS = (
    "source", "source_version", "metric", "unit", "group", "published_class",
    "linkage_status", "match_method", "reason", "count", "denominator",
)
MANIFEST_FIELDS = (
    "snapshot", "source", "source_version", "schema_version", "source_path", "url",
    "effective_url", "retrieved_at_utc", "http_status", "content_type", "etag",
    "last_modified", "bytes", "sha256", "git_blob_sha1", "request_id", "raw_locator",
    "container_sha256", "records_in_payload", "license", "citation", "upstream",
    "identity_rule_version", "config_sha256", "conda_lock_sha256",
)


def verify_pubchem(index, receipt, settings):
    if (index["benchmark_sha256"] != receipt["sha256"] or index["snapshot"] != receipt["snapshot"]
            or index["pubchem"] != settings["name"]):
        raise ValueError("PubChem index was created for a different benchmark or snapshot")
    raw_dir = Path(index["snapshot"]) / "raw" / settings["name"]
    responses = {}
    for token, expected_hash in index["responses"].items():
        path = raw_dir / f"{token}.json"
        metadata, records = read_response(path)
        if metadata["cache_sha256"] != expected_hash:
            raise ValueError(f"Cached PubChem response differs from the request index: {path}")
        responses[token] = metadata, {record["CID"]: record for record in records}
    return responses


def compare_structure(record, candidate, source):
    """Compare exact isomeric graphs and InChI without standardizing source structures."""
    with rdBase.BlockLogs():
        original = Chem.MolFromSmiles(record["smiles"].strip())
        if original is None or original.GetNumAtoms() == 0:
            return "invalid_or_missing_source_structure", ""
        if len(Chem.GetMolFrags(original)) != 1:
            return "unresolved_multicomponent_structure", ""
        if any(feature.specified != Chem.StereoSpecified.Specified
               for feature in Chem.FindPotentialStereo(original)):
            return "unspecified_source_stereochemistry", ""
        if any(not candidate.get(field) for field in ("InChI", "InChIKey", "SMILES")):
            return "incomplete_pubchem_identity", ""

        retrieved = Chem.MolFromSmiles(candidate["SMILES"])
        if retrieved is None or retrieved.GetNumAtoms() == 0:
            return "invalid_pubchem_structure", ""
        canonical = Chem.MolToSmiles(original, isomericSmiles=True)
        if canonical != Chem.MolToSmiles(retrieved, isomericSmiles=True):
            return "structure_disagreement", ""

        original_inchi = inchi.MolToInchi(original)
        if not missing(record["inchi"], source) and record["inchi"].strip() != original_inchi:
            return "source_inchi_disagrees_with_smiles", ""
        if not original_inchi.startswith("InChI=1S/") or original_inchi != candidate["InChI"]:
            return "inchi_disagreement", ""
        if inchi.InchiToInchiKey(original_inchi) != candidate["InChIKey"]:
            return "inchikey_disagreement", ""
    return "", canonical


def resolve_record(record, source, index, responses):
    method, query, reason = query_identity(record, source)
    fields = {
        "linkage_status": "excluded" if reason == "audit_only_group" else "quarantined",
        "match_method": method or "none",
        "linkage_reason": reason,
        "query_type": method,
        "query_value": query,
        "pubchem_request_id": "",
        "candidate_cids": "",
        "candidate_inchikey": "",
        "compound_id": "",
    }
    if reason:
        return fields, None

    entry = index["entries"][method][query]
    response_id = entry["response_id"]
    metadata, response_records = responses[response_id]
    suffix = f"/property/{','.join(PROPERTIES)}/JSON"
    requested_values = metadata["url"].removesuffix(suffix).rsplit("/", 1)[-1].split(",")
    if query not in requested_values:
        raise ValueError("The verified PubChem request did not include the indexed query")
    candidates = entry["candidate_cids"]
    fields["pubchem_request_id"] = response_id
    fields["candidate_cids"] = ";".join(str(cid) for cid in candidates)
    if entry["status"] == "not_found":
        if metadata["http_status"] != 404 or response_records or requested_values != [query]:
            raise ValueError("PubChem no-match is not backed by a typed not-found response")
        fields["linkage_reason"] = "pubchem_identifier_not_found"
        return fields, None
    if metadata["http_status"] != 200 or not candidates:
        raise ValueError("PubChem candidate lookup is not backed by a successful response")
    if not set(candidates) <= response_records.keys():
        raise ValueError("Indexed PubChem candidates are absent from their verified response")
    if entry["status"] == "discordant_lookup":
        fields["linkage_reason"] = "pubchem_lookup_disagrees_with_query"
        return fields, None
    if entry["status"] != "found":
        raise ValueError(f"Unrecognized PubChem lookup status: {entry['status']}")
    if len(candidates) > 1:
        fields["linkage_reason"] = "multiple_pubchem_candidates"
        return fields, None

    candidate = response_records[candidates[0]]
    fields["candidate_inchikey"] = candidate.get("InChIKey", "")
    query_key = "CID" if method == "cid" else "InChIKey"
    if str(candidate.get(query_key, "")) != query:
        raise ValueError("The candidate does not match the verified PubChem lookup")
    reason, canonical = compare_structure(record, candidate, source)
    if reason:
        fields["linkage_reason"] = reason
        return fields, None

    fields.update(linkage_status="matched", linkage_reason="exact_structure_agreement",
                  compound_id=candidate["InChIKey"])
    compound = {
        "compound_id": candidate["InChIKey"],
        "cid": candidate["CID"],
        "inchi": candidate["InChI"],
        "inchikey": candidate["InChIKey"],
        "smiles": candidate["SMILES"],
        "canonical_isomeric_smiles": canonical,
    }
    return fields, compound


def make_evidence(record, source, rule_version, linkage):
    return {
        "source": source["name"],
        "source_version": source["release"],
        "source_record_id": record["record_id"],
        "source_line_end": record["source_line_end"],
        "endpoint": source["endpoint"],
        "evidence_type": "curated_benchmark_label",
        "published_class": record["label"],
        "source_group": record["group"],
        "cohort_role": source["group_roles"][record["group"]],
        "reference_as_reported": record["reference"],
        "source_comments": record["comments"],
        "reported_name": record["name"],
        "reported_cid": record["cid"],
        "reported_inchi": record["inchi"],
        "reported_smiles": record["smiles"],
        "aggregate_logbb_as_reported": record["reported_logbb"],
        "source_threshold_as_reported": record["reported_threshold"],
        "measurement_status": "not_applicable_to_aggregate_label",
        "assay_metadata_status": "not_reported_for_individual_observations",
        "identity_rule_version": rule_version,
        **linkage,
    }


def reconcile_matches(linked, index, rule_version):
    compounds = []
    for compound_id, pairs in sorted(linked.items()):
        candidate_signatures = {
            (compound["cid"], compound["canonical_isomeric_smiles"]) for _, compound in pairs
        }
        classes = defaultdict(set)
        for observation, _ in pairs:
            classes[observation["cohort_role"]].add(observation["published_class"])
        reason = ""
        if len(candidate_signatures) != 1:
            reason = "nonunique_validated_identity"
        elif any(len(labels) > 1 for labels in classes.values()):
            reason = "conflicting_benchmark_labels_within_cohort"
        if reason:
            for observation, _ in pairs:
                observation.update(linkage_status="quarantined", linkage_reason=reason, compound_id="")
            continue
        compounds.append({
            **pairs[0][1],
            "compound_id": compound_id,
            "structure_status": "identity_verified_no_standardization",
            "identity_rule_version": rule_version,
            "pubchem_snapshot": Path(index["snapshot"]).name,
            "rdkit_version": rdBase.rdkitVersion,
        })
    return compounds


def build_qc(source, evidence, compounds):
    raw_count = len(evidence)

    def metric(name, count, denominator, *, unit="source_record", **dimensions):
        return dict(source=source["name"], source_version=source["release"], metric=name,
                    count=count, denominator=denominator, unit=unit, **dimensions)

    strata = Counter(
        (row["source_group"], row["published_class"], row["linkage_status"],
         row["match_method"], row["linkage_reason"]) for row in evidence
    )
    totals = Counter(row["linkage_status"] for row in evidence)
    group_counts = Counter(row["source_group"] for row in evidence)
    qc = [metric("raw_rows", raw_count, raw_count)]
    qc.extend(metric("disposition_total", totals[status], raw_count, linkage_status=status)
              for status in ("matched", "quarantined", "excluded"))
    qc.extend(metric("group_total", count, raw_count, group=group)
              for group, count in sorted(group_counts.items()))
    qc.extend(
        metric("linkage_detail", count, group_counts[group], group=group, published_class=label,
               linkage_status=status, match_method=method, reason=reason)
        for (group, label, status, method, reason), count in sorted(strata.items())
    )
    for field in ("reported_cid", "reported_inchi", "reported_smiles", "reference_as_reported",
                  "aggregate_logbb_as_reported", "source_threshold_as_reported"):
        qc.append(metric(f"present_{field}", sum(not missing(row[field], source) for row in evidence), raw_count))

    matched = [row for row in evidence if row["linkage_status"] == "matched"]
    identities = Counter(row["compound_id"] for row in matched)
    cohorts = defaultdict(set)
    references = defaultdict(set)
    for row in matched:
        cohorts[row["cohort_role"]].add(row["compound_id"])
        if not missing(row["reference_as_reported"], source):
            references[row["cohort_role"]].add(row["reference_as_reported"])
    if (sum(totals.values()) != raw_count or sum(strata.values()) != raw_count
            or set(identities) != {compound["compound_id"] for compound in compounds}
            or len(identities) != len(compounds)):
        raise ValueError("Evidence, QC and compound counts do not reconcile")

    qc.extend([
        metric("accepted_unique_compounds", len(compounds), len(compounds), unit="compound"),
        metric("repeated_exact_identities", sum(count > 1 for count in identities.values()),
               len(compounds), unit="compound"),
        metric("extra_rows_sharing_exact_identity", len(matched) - len(compounds), len(matched)),
        metric("primary_transfer_exact_identity_overlap", len(cohorts["primary"] & cohorts["transfer_only"]),
               len(cohorts["transfer_only"]), unit="transfer_compound"),
        metric("primary_transfer_identical_reference_field_overlap",
               len(references["primary"] & references["transfer_only"]),
               len(references["transfer_only"]), unit="transfer_reference_field"),
    ])
    return qc


def build_manifest(source, settings, receipt, index, responses, rule_version, config_path, lock_path):
    data_root = Path(os.environ["DATA"])
    snapshot = Path(receipt["snapshot"])
    common = {
        "snapshot": snapshot.name,
        "identity_rule_version": rule_version,
        "config_sha256": sha256(Path(config_path).read_bytes()).hexdigest(),
        "conda_lock_sha256": sha256(Path(lock_path).read_bytes()).hexdigest(),
    }
    rows = [{
        **{key: value for key, value in receipt.items() if key in MANIFEST_FIELDS},
        **common,
        "source_version": source["release"],
        "raw_locator": str(Path(receipt["raw_file"]).relative_to(data_root)),
        "records_in_payload": receipt["rows"],
        "license": source["license"],
        "citation": source["citation"],
        "upstream": source["repository"],
    }]
    for token, (metadata, candidates) in sorted(responses.items()):
        rows.append({
            **{key: value for key, value in metadata.items() if key in MANIFEST_FIELDS},
            **common,
            "source": settings["name"],
            "source_version": f"live@{metadata['retrieved_at_utc']}",
            "schema_version": settings["schema_version"],
            "request_id": token,
            "raw_locator": str((snapshot / "raw" / index["pubchem"] / f"{token}.json").relative_to(data_root)),
            "container_sha256": metadata["cache_sha256"],
            "records_in_payload": len(candidates),
            "license": settings["license"],
            "citation": settings["citation"],
            "upstream": settings["url"],
        })
    return rows


def run(workflow):
    source = workflow.config["source"]
    settings = workflow.config["pubchem"]
    rule_version = workflow.config["rule_version"]
    receipt = read_json(workflow.input.receipt)
    index = read_json(workflow.input.index)
    records = read_benchmark(receipt, source)
    responses = verify_pubchem(index, receipt, settings)
    evidence = []
    linked = defaultdict(list)
    for record in records:
        linkage, compound = resolve_record(record, source, index, responses)
        observation = make_evidence(record, source, rule_version, linkage)
        evidence.append(observation)
        if compound is not None:
            linked[observation["compound_id"]].append((observation, compound))
    compounds = reconcile_matches(linked, index, rule_version)
    qc = build_qc(source, evidence, compounds)
    manifest = build_manifest(source, settings, receipt, index, responses, rule_version,
                              workflow.input.config, workflow.input.lock)
    write_tsv(workflow.output.compounds, COMPOUND_FIELDS, compounds)
    write_tsv(workflow.output.evidence, EVIDENCE_FIELDS, evidence)
    write_tsv(workflow.output.qc, QC_FIELDS, qc)
    write_tsv(workflow.output.manifest, MANIFEST_FIELDS, manifest)
    logging.info("Reconciled %d evidence rows to %s; %d compounds, %d manifest rows",
                 len(evidence), dict(Counter(row["linkage_status"] for row in evidence)),
                 len(compounds), len(manifest))


with rule_log(snakemake.log[0]):
    run(snakemake)
