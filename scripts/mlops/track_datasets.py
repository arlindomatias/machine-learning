#!/usr/bin/env python3
"""Metadata-only MLflow dataset lineage for a Snakemake ``script:`` rule.

Named interface: input compounds, evidence, qc, manifest, config, locks, code;
params tracking_uri, experiment, optional run_name/repo_root; output receipt;
log[0] for progress and verification logs. Tracking is loopback HTTP only.
No rows, samples, raw structures, secrets, or artifacts are uploaded.
"""

import datetime as dt
import hashlib
import json
import logging
import os
import platform
import subprocess
import sys
import urllib.parse
import uuid
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")

import mlflow
import sqlalchemy
from mlflow import MlflowClient
from mlflow.data.meta_dataset import MetaDataset
from mlflow.data.sources import LocalArtifactDatasetSource
from mlflow.utils.mlflow_tags import MLFLOW_DATASET_CONTEXT

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
CONTEXTS = {
    "compounds": "compounds", "evidence": "evidence", "qc": "quality_control",
    "manifest": "manifest", "config": "config", "lock": "environment_lock",
    "code": "code",
}
INPUT_FIELDS = ("kind", "context", "name", "path", "source_type", "source",
                "sha256", "dataset_digest", "size_bytes")
DESCRIPTION = ("Metadata-only dataset lineage tracking; no rows, samples, raw "
               "structures, secrets, or artifacts uploaded.")


def utc_now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path):
    digest, total = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            total += len(chunk)
    return digest.hexdigest(), total


def paths(value, label, single=False):
    raw = [value] if isinstance(value, (str, os.PathLike)) else list(value)
    found = [Path(str(item)).expanduser().resolve() for item in raw]
    expected = "exactly one existing file" if single else "existing files"
    if not found or (single and len(found) != 1) or any(not p.is_file() for p in found):
        raise SystemExit(f"ERROR: {label} must contain {expected}.")
    return found


def validate_uri(uri):
    uri = str(uri).strip()
    parsed = urllib.parse.urlparse(uri)
    if (
        parsed.scheme != "http" or (parsed.hostname or "").lower() not in LOOPBACK_HOSTS
        or parsed.username is not None or parsed.password is not None
        or parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        raise SystemExit(
            f"ERROR: refusing non-loopback or non-HTTP tracking URI {uri!r}; "
            "use http://127.0.0.1:<port> or equivalent loopback HTTP."
        )
    return uri.rstrip("/")


def git(root, *args, check=True):
    completed = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        if check:
            raise SystemExit(f"ERROR: git {' '.join(args)} failed: {completed.stderr.strip()}")
        return None
    return completed.stdout


def repo_state(explicit):
    if explicit:
        root = Path(str(explicit)).expanduser().resolve()
        if not root.is_dir():
            raise SystemExit(f"ERROR: repo_root is not a directory: {root}")
    else:
        root = None
        for candidate in (Path.cwd(), Path(__file__).resolve().parent):
            found = git(candidate, "rev-parse", "--show-toplevel", check=False)
            if found and found.strip():
                root = Path(found.strip()).resolve()
                break
        if root is None:
            raise SystemExit("ERROR: cannot locate Git repository root; pass params.repo_root.")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=normal")
    lines = status.splitlines()
    state = {
        "commit": git(root, "rev-parse", "HEAD").strip(),
        "branch": git(root, "branch", "--show-current").strip() or "(detached)",
        "dirty": bool(lines),
        "status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "status_porcelain": lines,
        "status_porcelain_json": json.dumps(lines, ensure_ascii=False),
    }
    return root, state


def build_inputs(specs, repo_root):
    seen, records = set(), []
    for kind, path in specs:
        if (kind, path) in seen:
            raise SystemExit(f"ERROR: duplicate {kind} input: {path}")
        seen.add((kind, path))
        sha256, size_bytes = sha256_file(path)
        digest = sha256[:32]  # MLflow Dataset.digest is limited to 36 characters.
        try:
            display = path.relative_to(repo_root).as_posix()
        except ValueError:
            display = path.as_posix()
        name = f"{kind}:{display}"
        if len(name) > 500:
            raise SystemExit(f"ERROR: dataset name exceeds MLflow limit (500): {name}")
        source = LocalArtifactDatasetSource(str(path))
        records.append({
            "kind": kind, "context": CONTEXTS[kind], "name": name, "path": str(path),
            "source_type": "local", "source": source.to_json(), "sha256": sha256,
            "dataset_digest": digest, "size_bytes": size_bytes,
            "dataset": MetaDataset(source=source, name=name, digest=digest),
            "input_tags": {
                "dataset.kind": kind, "dataset.sha256": sha256,
                "dataset.size_bytes": str(size_bytes),
            },
        })
    return records


def verify_run(client, run_id, experiment_id, expected_tags, inputs):
    run = client.get_run(run_id)
    got = list(run.inputs.dataset_inputs)
    by_name = {item.dataset.name: item for item in got}
    matched = len(got) == len(inputs) == len(by_name)
    for expected in inputs if matched else []:
        item = by_name.get(expected["name"])
        if item is None:
            matched = False
            break
        tags = {tag.key: tag.value for tag in item.tags}
        expected_input_tags = {**expected["input_tags"],
                               MLFLOW_DATASET_CONTEXT: expected["context"]}
        if not (
            item.dataset.digest == expected["dataset_digest"]
            and item.dataset.source_type == expected["source_type"]
            and item.dataset.source == expected["source"]
            and item.dataset.schema is None and item.dataset.profile is None
            and tags == expected_input_tags
        ):
            matched = False
            break
    checks = {
        "run_status_finished": run.info.status == "FINISHED",
        "run_experiment_id_matches": run.info.experiment_id == experiment_id,
        "run_tags_match": all(run.data.tags.get(k) == v for k, v in expected_tags.items()),
        "description_matches": run.data.tags.get("mlflow.note.content") == DESCRIPTION,
        "dataset_inputs_match": matched,
        "no_artifacts_uploaded": client.list_artifacts(run_id) == [],
    }
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise SystemExit(f"ERROR: post-log retrieval verification failed: {failed}")
    verification = {
        "method": "MlflowClient.get_run", "ok": True,
        "verified_at_utc": utc_now(), "checks": checks,
        "dataset_inputs_retrieved": len(got),
    }
    return run, verification


def setup_logging(path):
    path = Path(str(path)).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(path, encoding="utf-8")], force=True,
    )
    return logging.getLogger("dataset_tracking"), path


def main():
    sm = snakemake
    log, log_path = setup_logging(sm.log[0])
    tracking_uri = validate_uri(sm.params.tracking_uri)
    experiment = str(sm.params.experiment).strip()
    if not experiment:
        raise SystemExit("ERROR: params.experiment must not be empty.")
    repo_root, git_state = repo_state(getattr(sm.params, "repo_root", None))
    receipt_path = Path(str(sm.output.receipt)).expanduser().resolve()

    specs = [
        ("compounds", paths(sm.input.compounds, "input.compounds", True)[0]),
        ("evidence", paths(sm.input.evidence, "input.evidence", True)[0]),
        ("manifest", paths(sm.input.manifest, "input.manifest", True)[0]),
    ]
    for kind, value, label in (("qc", sm.input.qc, "input.qc"),
                               ("config", sm.input.config, "input.config"),
                               ("lock", sm.input.locks, "input.locks"),
                               ("code", sm.input.code, "input.code")):
        specs += [(kind, path) for path in paths(value, label)]

    log.info("Tracking metadata-only lineage: experiment=%s uri=%s", experiment, tracking_uri)
    inputs = build_inputs(specs, repo_root)
    if receipt_path in {Path(item["path"]) for item in inputs}:
        raise SystemExit(f"ERROR: receipt path cannot also be an input: {receipt_path}")

    created_at = utc_now()
    env_state = {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": f"{platform.system()} {platform.release()} {platform.machine()}",
        "mlflow_version": mlflow.__version__,
        "sqlalchemy_version": sqlalchemy.__version__,
        "conda_env": Path(sys.prefix).resolve().name,
    }
    run_name = str(getattr(sm.params, "run_name", "") or "").strip()
    if not run_name:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_name = f"dataset-lineage-{stamp}-{uuid.uuid4().hex[:8]}"
    run_tags = {
        "dataset_tracking.schema_version": "1",
        "dataset_tracking.purpose": "dataset-lineage",
        "dataset_tracking.data_uploaded": "false",
        "dataset_tracking.script": "scripts/mlops/track_datasets.py",
        "dataset_tracking.created_at_utc": created_at,
        "git.commit": git_state["commit"], "git.branch": git_state["branch"],
        "git.dirty": "true" if git_state["dirty"] else "false",
        "git.status_sha256": git_state["status_sha256"],
        "git.status_entries": str(len(git_state["status_porcelain"])),
        "environment.python_version": env_state["python_version"],
        "environment.python_implementation": env_state["python_implementation"],
        "environment.platform": env_state["platform"],
        "environment.mlflow_version": env_state["mlflow_version"],
        "environment.sqlalchemy_version": env_state["sqlalchemy_version"],
        "environment.conda_env": env_state["conda_env"],
    }
    if len(git_state["status_porcelain_json"]) <= 6000:
        run_tags["git.status_porcelain"] = git_state["status_porcelain_json"]

    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    existing = client.get_experiment_by_name(experiment)
    if existing is None:
        experiment_id = client.create_experiment(
            name=experiment,
            tags={"purpose": "dataset-tracking", "scientific_data": "false"},
        )
    elif existing.lifecycle_stage != "active":
        raise SystemExit(f"ERROR: experiment {experiment!r} is not active "
                         f"(lifecycle_stage={existing.lifecycle_stage!r}).")
    else:
        experiment_id = existing.experiment_id

    with mlflow.start_run(experiment_id=experiment_id, run_name=run_name,
                          tags=run_tags, description=DESCRIPTION) as run:
        run_id = run.info.run_id
        for item in inputs:
            mlflow.log_input(item["dataset"], context=item["context"], tags=item["input_tags"])
    log.info("Logged run_id=%s with %d metadata-only inputs", run_id, len(inputs))

    retrieved, verification = verify_run(client, run_id, experiment_id, run_tags, inputs)
    log.info("Retrieved and verified run_id=%s: %s", run_id, verification["checks"])
    ui_url = f"{tracking_uri}/#/experiments/{experiment_id}/runs/{run_id}"
    receipt = {
        "schema_version": 1, "ok": True, "created_at_utc": created_at,
        "tracking_uri": tracking_uri, "experiment": experiment,
        "experiment_id": experiment_id, "run_id": run_id, "run_name": run_name,
        "status": retrieved.info.status, "ui_run_url": ui_url,
        "uploads": "metadata_only",
        "inputs": [{key: item[key] for key in INPUT_FIELDS} for item in inputs],
        "git": {key: git_state[key] for key in
                ("commit", "branch", "dirty", "status_sha256", "status_porcelain")},
        "environment": env_state, "verification": verification,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = receipt_path.with_name(f".{receipt_path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, receipt_path)
    log.info("Wrote receipt %s (logs: %s)", receipt_path, log_path)
    print(json.dumps({
        "ok": True, "receipt": str(receipt_path), "run_id": run_id,
        "experiment_id": experiment_id, "ui_run_url": ui_url,
        "inputs": len(inputs), "verification": verification["checks"],
    }, sort_keys=True))


main()
