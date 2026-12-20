"""Reconcile PubChem identifiers and summarize only exact development matches."""

import csv
import hashlib
import json
import logging
import re
import subprocess
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow

sys.path.insert(0, str(Path(snakemake.scriptdir).parent / "acquisition"))
from phase2_io import rule_log, write_tsv


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path, delimiter="\t"):
    with open(path, encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream, delimiter=delimiter, strict=True)


def summarize(sm):
    cfg = sm.params.settings
    dev = {r["structure_id"]: r["scaffold_fold"] for r in read(sm.input.development)}
    scaffolds = {r["structure_id"]: r["scaffold_id"] for r in read(sm.input.index)
                 if r["structure_id"] in dev}
    keys = {r["compound_id"]: r["structure_id"] for r in read(sm.input.membership)
            if r["structure_id"] in dev and r["strict_primary"] == "1"}
    by_cid = {r["cid"]: keys[r["compound_id"]] for r in read(sm.input.compounds)
              if r["compound_id"] in keys}
    if set(by_cid.values()) != set(dev) or set(scaffolds) != set(dev):
        raise ValueError("Incomplete development identity map")
    links = {}
    statuses = Counter()
    for link in read(sm.input.links):
        sid = link["sid"]
        if sid in links or not link["status"]:
            raise ValueError("Invalid SID linkage")
        links[sid] = link
        statuses[link["status"]] += 1
    qc = list(read(sm.input.qc))
    if len(qc) != len(statuses) or {r["status"]: int(r["count"]) for r in qc} != dict(statuses):
        raise ValueError("Status counts disagree with linkage QC")

    forms = defaultdict(list)
    matched = defaultdict(list)
    for row in read(sm.input.assay, ","):
        tag = row["PUBCHEM_RESULT_TAG"]
        if tag in {"RESULT_TYPE", "RESULT_DESCR"}:
            continue
        cid = row["PUBCHEM_CID"]
        link = links.pop(row["PUBCHEM_SID"])
        if link["cid"] != cid or link["result_tag"] != tag:
            raise ValueError("Assay identifier mismatch")
        forms[cid].append(row["PUBCHEM_EXT_DATASOURCE_SMILES"])
        if link["status"] != "exact":
            if link["structure_id"]:
                raise ValueError("Unmasked ambiguous link")
            continue
        structure = link["structure_id"]
        if by_cid.get(cid) != structure or structure not in dev:
            raise ValueError("Non-development or discordant exact match")
        matched[structure].append(row)
    if links or len(forms) != cfg["expected_cids"] or sum(statuses.values()) != cfg["expected_sids"]:
        raise ValueError("Incomplete assay reconciliation")

    repeated = {cid for cid, rows in forms.items() if len(rows) > 1}
    result = dict(development=len(dev), source_sids=sum(statuses.values()), source_cids=len(forms),
                  repeated_cids=len(repeated), repeated_cids_same_smiles=sum(
                      len(set(forms[cid])) == 1 for cid in repeated),
                  repeated_cids_in_development=len(repeated.intersection(by_cid)),
                  shared_cids=len(set(forms).intersection(by_cid)), exact_sids=statuses["exact"],
                  exact_structures=len(matched), masked_sids=sum(statuses.values()) - statuses["exact"],
                  distinct_nonempty_scaffolds=len({scaffolds[k] for k in matched} - {""}),
                  without_scaffold=sum(not scaffolds[k] for k in matched))
    for fold in sorted(set(dev.values())):
        result[f"exact_fold_{fold}"] = sum(dev[k] == fold for k in matched)
        for outcome in ("active", "inactive"):
            result[f"{outcome}_sids_fold_{fold}"] = sum(
                row["PUBCHEM_ACTIVITY_OUTCOME"].strip().lower() == outcome
                for k, rows in matched.items() if dev[k] == fold for row in rows)
    counts = Counter()
    for observations in matched.values():
        outcomes = set()
        for row in observations:
            outcome = row["PUBCHEM_ACTIVITY_OUTCOME"].strip().lower()
            phenotype = row["Phenotype"].strip().lower()
            if phenotype not in {"high", "moderate", "low"}:
                raise ValueError("Unexpected assay phenotype")
            counts[phenotype] += 1
            counts["class_note"] += bool(re.fullmatch(r"Class = [01]", row["Analysis Comment"].strip()))
            if outcome in ("active", "inactive"):
                outcomes.add(outcome)
                counts[outcome] += 1
            else:
                counts["other"] += 1
            counts["comment"] += bool(row["Analysis Comment"].strip() or row["PUBCHEM_ASSAYDATA_COMMENT"].strip())
            raw = row["Permeability"].strip()
            if not raw:
                counts["missing"] += 1
                continue
            try:
                value = Decimal(raw)
                if not value.is_finite() or value < 0:
                    raise InvalidOperation
            except InvalidOperation:
                counts["qualified_or_invalid"] += 1
                counts["lower_bound"] += bool(re.fullmatch(r">\s*\d+(?:\.\d+)?", raw))
                continue
            counts["numeric"] += 1
            counts["boundary"] += value == cfg["boundary"]
            counts["discordant"] += ((value < cfg["boundary"] and outcome == "active")
                                     or (value > cfg["boundary"] and outcome == "inactive"))
        counts["conflicting_structures"] += len(outcomes) > 1
    for field in ("active", "inactive", "other", "high", "moderate", "low", "comment",
                  "class_note", "missing", "qualified_or_invalid", "lower_bound",
                  "numeric", "boundary", "discordant", "conflicting_structures"):
        result["exact_" + field] = counts[field]
    if counts["numeric"] + counts["missing"] + counts["qualified_or_invalid"] != statuses["exact"]:
        raise ValueError("Incomplete measurement accounting")
    return result


def main(sm):
    cfg = sm.params.settings
    tags = {f"sha256.{k}": digest(path) for k, path in sm.input.items()}
    for name, expected in sm.params.hashes.items():
        if tags[f"sha256.{name}"] != expected:
            raise ValueError(f"Changed frozen input: {name}")
    receipt = json.loads(Path(sm.input.receipt).read_text())
    for name, (suffix, expected) in cfg["files"].items():
        if receipt[name]["sha256"] != expected or receipt[name]["url"] != cfg["base"] + suffix:
            raise ValueError("Source receipt mismatch")
    totals = summarize(sm)
    write_tsv(sm.output.table, totals.keys(), [totals])
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    with mlflow.start_run(experiment_id=experiment.experiment_id, run_name="phase6-assay-coverage",
                          tags=tags) as run:
        mlflow.log_params({k: cfg[k] for k in ("aid", "version", "revision", "snapshot", "boundary")})
        mlflow.log_metrics(totals)
        for path in (sm.input.receipt, sm.input.qc, sm.output.table):
            mlflow.log_artifact(path)
            with TemporaryDirectory() as tmp:
                copy = mlflow.artifacts.download_artifacts(run_id=run.info.run_id,
                    artifact_path=Path(path).name, dst_path=tmp)
                if digest(copy) != digest(path):
                    raise ValueError("Assay audit artifact mismatch")
    Path(sm.output.run).write_text(run.info.run_id + "\n")
    logging.info("Verified coverage run %s", run.info.run_id)


with rule_log(snakemake.log[0]):
    main(snakemake)
