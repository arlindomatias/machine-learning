#!/usr/bin/env python3
"""Importable MLflow tracking helper for baseline and nested fold runs (Phase 4).

Public API:
    with baseline_run(tracking_uri, experiment, name, params, inputs,
                      feature_receipt) as parent_id:
        with fold_run(fold) as child_id:
            log_results(metrics, artifacts=())

The helper records metadata-only dataset lineage, SHA-256 digests, active
feature-run lineage, Git state, environment versions, explicit scalar params,
and explicit metrics. It never parses feature matrices, labels, split members
or holdout data: input files are streamed only for hashing. Only aggregate
plot/table artifacts (.png/.pdf/.svg/.csv/.tsv/.csv.gz/.tsv.gz) may be logged
explicitly.
`mlflow.sklearn.autolog` is disabled because MLflow 3.18.1 logs training
metrics and `estimator.html` even with `log_models=False`,
`log_datasets=False`, and `log_post_training_metrics=False`; it is therefore
not compatible with params-only tracking. Loopback HTTP tracking is required.
"""

import contextvars
import datetime as dt
import hashlib
import json
import math
import numbers
import os
import platform
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")

import mlflow
import sqlalchemy
from mlflow import MlflowClient
from mlflow.data.meta_dataset import MetaDataset
from mlflow.data.sources import LocalArtifactDatasetSource
from mlflow.utils.mlflow_tags import MLFLOW_DATASET_CONTEXT, MLFLOW_PARENT_RUN_ID

__all__ = ["baseline_run", "fold_run", "log_results"]
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
ARTIFACT_DIRS = {
    ".png": "plots", ".pdf": "plots", ".svg": "plots",
    ".csv": "tables", ".tsv": "tables",
    ".csv.gz": "tables", ".tsv.gz": "tables",
}
ROLE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
MAX_PARAM_KEY = 250
MAX_PARAM_VALUE = 6000
MAX_TAG_VALUE = 8000
SKLEARN_AUTOLOG_STATUS = "disabled_incompatible"
DESCRIPTION = (
    "Baseline tracking: metadata-only dataset and feature-run lineage, explicit "
    "params/metrics, and aggregate plots/tables only; no raw data, labels, "
    "models, or holdout access."
)
FOLD_DESCRIPTION = (
    "Nested fold run under a baseline parent; explicit metrics and aggregate "
    "plots/tables only; sklearn autolog disabled."
)
_STATE = contextvars.ContextVar("baseline_tracking_state", default=None)


def _utc_now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path):
    digest, total = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            total += len(chunk)
    return digest.hexdigest(), total


def _validate_uri(uri):
    if not isinstance(uri, str) or not uri.strip():
        raise ValueError("tracking_uri must be a non-empty loopback HTTP URL.")
    cleaned = uri.strip()
    parsed = urllib.parse.urlparse(cleaned)
    if (
        parsed.scheme != "http" or (parsed.hostname or "").lower() not in LOOPBACK_HOSTS
        or parsed.username is not None or parsed.password is not None
        or parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        raise ValueError(
            f"refusing non-loopback or non-HTTP tracking URI {cleaned!r}; "
            "use http://127.0.0.1:<port> or equivalent loopback HTTP."
        )
    return cleaned.rstrip("/")


def _single_path(value, label):
    if isinstance(value, (str, os.PathLike)):
        path = Path(str(value)).expanduser().resolve()
    else:
        raise TypeError(f"{label} must be a single path.")
    if not path.is_file():
        raise FileNotFoundError(f"{label} does not exist as a file: {path}")
    return path


def _git(root, *args, check=True):
    completed = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        if check:
            raise RuntimeError(f"git {' '.join(args)} failed: {completed.stderr.strip()}")
        return None
    return completed.stdout


def _repo_state():
    root = None
    for candidate in (Path.cwd(), Path(__file__).resolve().parent):
        found = _git(candidate, "rev-parse", "--show-toplevel", check=False)
        if found and found.strip():
            root = Path(found.strip()).resolve()
            break
    if root is None:
        raise RuntimeError("cannot locate Git repository root for tracking metadata.")
    status = _git(root, "status", "--porcelain=v1", "--untracked-files=normal")
    lines = status.splitlines()
    return {
        "root": root,
        "commit": _git(root, "rev-parse", "HEAD").strip(),
        "branch": _git(root, "branch", "--show-current").strip() or "(detached)",
        "dirty": bool(lines),
        "status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "status_porcelain": lines,
        "status_porcelain_json": json.dumps(lines, ensure_ascii=False),
    }


def _env_state():
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": f"{platform.system()} {platform.release()} {platform.machine()}",
        "mlflow_version": mlflow.__version__,
        "sqlalchemy_version": sqlalchemy.__version__,
        "conda_env": Path(sys.prefix).resolve().name,
    }


def _flat_params(params):
    if not isinstance(params, Mapping):
        raise TypeError("params must be a flat dict of scalar values.")
    clean = {}
    for key, value in params.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("params keys must be non-empty strings.")
        if isinstance(value, (Mapping, list, tuple, set)):
            raise TypeError(f"params[{key!r}] must be scalar; params must be flat.")
        if value is None:
            text = "null"
        elif isinstance(value, bool):
            text = "true" if value else "false"
        elif isinstance(value, str):
            text = value
        elif isinstance(value, numbers.Real):
            text = str(value)
        else:
            raise TypeError(f"params[{key!r}] must be a scalar value.")
        if len(key) > MAX_PARAM_KEY:
            raise ValueError(f"params key too long: {key!r}")
        if len(text) > MAX_PARAM_VALUE:
            raise ValueError(f"params value too long for {key!r}")
        clean[key] = text
    return clean


def _dataset_input(kind, role, context, prefix, path, sha256, size_bytes,
                   repo_root, extra_tags=None):
    try:
        display = path.relative_to(repo_root).as_posix()
    except ValueError:
        display = path.as_posix()
    name = f"{prefix}:{display}"
    if len(name) > 500:
        raise ValueError(f"dataset name exceeds MLflow limit (500): {name}")
    source = LocalArtifactDatasetSource(str(path))
    tags = {
        "dataset.kind": kind,
        "dataset.role": role,
        "dataset.sha256": sha256,
        "dataset.size_bytes": str(size_bytes),
    }
    if extra_tags:
        tags.update(extra_tags)
    return {
        "kind": kind, "role": role, "context": context, "name": name,
        "path": str(path), "source_type": "local", "source": source.to_json(),
        "sha256": sha256, "dataset_digest": sha256[:32],
        "size_bytes": size_bytes,
        "dataset": MetaDataset(source=source, name=name, digest=sha256[:32]),
        "input_tags": tags,
    }


def _baseline_inputs(inputs, repo_root):
    if not isinstance(inputs, Mapping) or not inputs:
        raise ValueError("inputs must be a non-empty dict mapping role -> single path.")
    records, seen = [], {}
    for role, value in inputs.items():
        if not isinstance(role, str) or not ROLE_RE.match(role) or len(role) > 100:
            raise ValueError(f"invalid input role {role!r}; use [A-Za-z0-9_.-]+.")
        path = _single_path(value, f"inputs[{role!r}]")
        if path in seen:
            raise ValueError(f"duplicate input path for roles {seen[path]!r} and {role!r}: {path}")
        seen[path] = role
        sha256, size_bytes = _sha256_file(path)
        records.append(_dataset_input(
            "baseline_input", role, role, f"input:{role}", path,
            sha256, size_bytes, repo_root,
        ))
    return records


def _feature_receipt(path, expected_uri):
    path = _single_path(path, "feature_receipt")
    sha256, size_bytes = _sha256_file(path)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot parse feature_receipt {path}: {exc}") from exc
    if not isinstance(document, Mapping):
        raise ValueError("feature_receipt must be a JSON object.")
    verification = document.get("verification")
    checks = verification.get("checks") if isinstance(verification, Mapping) else None
    if (
        document.get("schema_version") != 1 or document.get("ok") is not True
        or document.get("uploads") != "metadata_only"
        or document.get("status") != "FINISHED"
        or not isinstance(verification, Mapping) or verification.get("ok") is not True
        or not isinstance(checks, Mapping) or not checks
        or not all(value is True for value in checks.values())
    ):
        raise ValueError(
            "feature_receipt must be a successful metadata-only schema_version=1 "
            "FINISHED feature tracking receipt."
        )
    fields = {}
    for key in ("run_id", "experiment_id", "experiment", "representation"):
        value = document.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"feature_receipt has no non-empty {key}.")
        fields[key] = value.strip()
    source_uri = _validate_uri(str(document.get("tracking_uri") or ""))
    if source_uri != expected_uri:
        raise ValueError(
            f"feature_receipt tracking_uri {source_uri!r} does not match "
            f"baseline tracking_uri {expected_uri!r}."
        )
    fields.update({
        "path": path, "sha256": sha256, "size_bytes": size_bytes,
        "tracking_uri": source_uri,
    })
    return fields


def _validate_active_upstream(client, receipt):
    run_id = receipt["run_id"]
    try:
        run = client.get_run(run_id)
    except Exception as exc:
        raise RuntimeError(f"feature run {run_id} cannot be retrieved: {exc}") from exc
    if run.info.lifecycle_stage != "active":
        raise RuntimeError(f"feature run {run_id} is not active: {run.info.lifecycle_stage}")
    if run.info.status != "FINISHED":
        raise RuntimeError(f"feature run {run_id} is not FINISHED: {run.info.status}")
    if str(run.info.experiment_id) != receipt["experiment_id"]:
        raise RuntimeError(
            f"feature run {run_id} experiment_id {run.info.experiment_id} does not "
            f"match receipt {receipt['experiment_id']}."
        )
    experiment = client.get_experiment(run.info.experiment_id)
    if experiment is None or experiment.lifecycle_stage != "active":
        raise RuntimeError(f"feature run experiment {run.info.experiment_id} is not active.")
    if experiment.name != receipt["experiment"]:
        raise RuntimeError(
            f"feature run experiment name {experiment.name!r} does not match "
            f"receipt {receipt['experiment']!r}."
        )
    tags = run.data.tags
    if tags.get("feature_tracking.schema_version") != "1":
        raise RuntimeError(f"feature run {run_id} has an unknown feature-tracking schema.")
    if tags.get("feature_tracking.purpose") != "feature-lineage":
        raise RuntimeError(f"feature run {run_id} is not a feature-lineage run.")
    if tags.get("feature_tracking.data_uploaded") != "false":
        raise RuntimeError(f"feature run {run_id} does not record data_uploaded=false.")
    if tags.get("feature.representation") != receipt["representation"]:
        raise RuntimeError(
            f"feature run {run_id} representation tag does not match receipt "
            f"{receipt['representation']!r}."
        )


def _disable_sklearn_autolog():
    try:
        import mlflow.sklearn as sklearn_autolog
    except ImportError:
        return
    sklearn_autolog.autolog(disable=True, silent=True)


def _experiment_id(client, name):
    existing = client.get_experiment_by_name(name)
    if existing is None:
        return client.create_experiment(
            name=name,
            tags={"purpose": "baseline-tracking", "scientific_data": "false"},
        )
    if existing.lifecycle_stage != "active":
        raise RuntimeError(f"experiment {name!r} is not active: {existing.lifecycle_stage}")
    return existing.experiment_id


def _common_tags(git_state, env_state, receipt, role, created_at):
    tags = {
        "baseline_tracking.schema_version": "1",
        "baseline_tracking.purpose": "baseline-experiment",
        "baseline_tracking.role": role,
        "baseline_tracking.data_uploaded": "false",
        "baseline_tracking.script": "scripts/mlops/baseline_tracking.py",
        "baseline_tracking.created_at_utc": created_at,
        "baseline_tracking.sklearn_autolog": SKLEARN_AUTOLOG_STATUS,
        "source.feature_run_id": receipt["run_id"],
        "source.feature_experiment_id": receipt["experiment_id"],
        "source.feature_experiment": receipt["experiment"],
        "source.feature_representation": receipt["representation"],
        "source.feature_tracking_uri": receipt["tracking_uri"],
        "source.feature_receipt_sha256": receipt["sha256"],
        "git.commit": git_state["commit"],
        "git.branch": git_state["branch"],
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
        tags["git.status_porcelain"] = git_state["status_porcelain_json"]
    return tags


def _check_tags(tags):
    for key, value in tags.items():
        if not isinstance(key, str) or not key or len(key) > 250:
            raise ValueError(f"invalid tag key: {key!r}")
        if not isinstance(value, str) or len(value) > MAX_TAG_VALUE:
            raise ValueError(f"invalid or too-long tag value for {key!r}")
    return tags


def _flat_metrics(metrics):
    if not isinstance(metrics, Mapping):
        raise TypeError("metrics must be a flat dict of scalar numbers.")
    clean = {}
    for key, value in metrics.items():
        if not isinstance(key, str) or not key.strip() or len(key) > 250:
            raise ValueError(f"invalid metric key: {key!r}")
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise TypeError(f"metric {key!r} must be a scalar number.")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"metric {key!r} must be finite.")
        clean[key] = number
    return clean


def _artifact_dir(path):
    name = path.name.lower()
    for suffix in sorted(ARTIFACT_DIRS, key=len, reverse=True):
        if name.endswith(suffix):
            return ARTIFACT_DIRS[suffix]
    raise ValueError(
        f"artifact {path} has disallowed suffix; only aggregate plot/table files "
        "(.png/.pdf/.svg/.csv/.tsv/.csv.gz/.tsv.gz) may be logged."
    )


def _artifact_paths(artifacts, registered_paths, logged_destinations):
    if artifacts is None:
        artifacts = ()
    if isinstance(artifacts, (str, os.PathLike)):
        raise TypeError("artifacts must be an iterable of paths, not a single path.")
    records = []
    for index, value in enumerate(artifacts):
        path = _single_path(value, f"artifacts[{index}]")
        folder = _artifact_dir(path)
        if path in registered_paths:
            raise ValueError(f"artifact cannot be a registered input file: {path}")
        destination = f"{folder}/{path.name}"
        if destination in logged_destinations or any(
            record["destination"] == destination for record in records
        ):
            raise ValueError(f"duplicate artifact destination: {destination}")
        records.append({"path": path, "artifact_path": folder,
                        "destination": destination})
    return records


def _list_artifact_files(client, run_id, path=None):
    found = []
    for item in client.list_artifacts(run_id, path):
        if item.is_dir:
            found.extend(_list_artifact_files(client, run_id, item.path))
        else:
            found.append(item.path)
    return sorted(found)


def _verify_run(client, run_id, experiment_id, run_name, description,
                expected_params, expected_tags, inputs, expected_metrics,
                expected_artifacts, parent_run_id=None):
    run = client.get_run(run_id)
    got = list(run.inputs.dataset_inputs) if run.inputs else []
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
        "run_active": run.info.lifecycle_stage == "active",
        "run_status_finished": run.info.status == "FINISHED",
        "run_experiment_id_matches": str(run.info.experiment_id) == str(experiment_id),
        "run_name_matches": run.info.run_name == run_name,
        "params_match": run.data.params == expected_params,
        "metrics_match": run.data.metrics == expected_metrics,
        "run_tags_match": all(run.data.tags.get(k) == v
                              for k, v in expected_tags.items()),
        "description_matches": run.data.tags.get("mlflow.note.content") == description,
        "dataset_inputs_match": matched,
        "artifacts_match": _list_artifact_files(client, run_id) == sorted(expected_artifacts),
    }
    if parent_run_id is not None:
        checks["parent_run_id_matches"] = (
            run.data.tags.get(MLFLOW_PARENT_RUN_ID) == parent_run_id
        )
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise RuntimeError(f"post-log retrieval verification failed for run {run_id}: {failed}")
    return run


@contextmanager
def baseline_run(tracking_uri, experiment, name, params, inputs, feature_receipt):
    """Open a parent baseline run linked to an active feature-tracking run.

    Yields the parent MLflow run_id. Records metadata-only dataset inputs,
    source feature receipt/run lineage, flat scalar params, Git/environment
    metadata and validates readback after the run finishes.
    """
    if _STATE.get() is not None:
        raise RuntimeError("baseline_run() cannot be nested.")
    tracking_uri = _validate_uri(tracking_uri)
    if not isinstance(experiment, str) or not experiment.strip():
        raise ValueError("experiment must be a non-empty string.")
    experiment = experiment.strip()
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 250:
        raise ValueError("name must be a non-empty string of at most 250 characters.")
    name = name.strip()
    clean_params = _flat_params(params)
    git_state = _repo_state()
    env_state = _env_state()
    input_records = _baseline_inputs(inputs, git_state["root"])
    receipt = _feature_receipt(feature_receipt, tracking_uri)

    registered_paths = {Path(item["path"]) for item in input_records}
    if receipt["path"] in registered_paths:
        raise ValueError(
            f"feature_receipt path must not also be in inputs: {receipt['path']}"
        )
    receipt_record = _dataset_input(
        "feature_receipt", "feature_receipt", "feature_tracking_receipt",
        "feature_receipt", receipt["path"], receipt["sha256"],
        receipt["size_bytes"], git_state["root"],
        extra_tags={"source.feature_run_id": receipt["run_id"]},
    )
    all_inputs = input_records + [receipt_record]
    registered_paths.add(receipt["path"])

    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    _validate_active_upstream(client, receipt)
    experiment_id = _experiment_id(client, experiment)
    _disable_sklearn_autolog()

    created_at = _utc_now()
    run_tags = _common_tags(git_state, env_state, receipt, "baseline", created_at)
    run_tags.update({
        "dataset.input_count": str(len(input_records)),
        "dataset.input_roles": ",".join(sorted(inputs)),
        "dataset.feature_receipt_sha256": receipt["sha256"],
    })
    for item in input_records:
        run_tags[f"dataset.{item['role']}.sha256"] = item["sha256"]
    _check_tags(run_tags)

    state = {
        "tracking_uri": tracking_uri,
        "experiment_id": experiment_id,
        "client": client,
        "repo_root": git_state["root"],
        "git_state": git_state,
        "env_state": env_state,
        "receipt": receipt,
        "parent_run_id": None,
        "fold_run_id": None,
        "target_run_id": None,
        "registered_paths": registered_paths,
        "artifact_destinations": {},
        "expected_metrics": {},
        "expected_artifacts": {},
    }
    token = _STATE.set(state)
    try:
        with mlflow.start_run(
            experiment_id=experiment_id, run_name=name, tags=run_tags,
            description=DESCRIPTION, log_system_metrics=False,
        ) as run:
            parent_id = run.info.run_id
            state["parent_run_id"] = parent_id
            state["target_run_id"] = parent_id
            mlflow.log_params(clean_params)
            for item in all_inputs:
                mlflow.log_input(item["dataset"], context=item["context"],
                                 tags=item["input_tags"])
            yield parent_id
        _verify_run(
            client, parent_id, experiment_id, name, DESCRIPTION,
            clean_params, run_tags, all_inputs,
            state["expected_metrics"].get(parent_id, {}),
            state["expected_artifacts"].get(parent_id, []),
        )
    finally:
        _STATE.reset(token)


@contextmanager
def fold_run(fold):
    """Open a nested child run for a fold inside an active baseline_run()."""
    state = _STATE.get()
    if state is None:
        raise RuntimeError("fold_run() requires an active baseline_run() context.")
    if state["fold_run_id"] is not None:
        raise RuntimeError("fold_run() cannot be nested inside another fold_run().")
    active = mlflow.active_run()
    if active is None or active.info.run_id != state["target_run_id"]:
        raise RuntimeError("active MLflow run does not match the baseline_run() context.")
    if isinstance(fold, (Mapping, list, tuple, set)) or fold is None:
        raise TypeError("fold must be a scalar label (for example an int or string).")
    fold_label = str(fold).strip()
    if not fold_label or len(fold_label) > 200 or any(ord(ch) < 32 for ch in fold_label):
        raise ValueError("fold must be a non-empty printable label of at most 200 characters.")
    _disable_sklearn_autolog()
    created_at = _utc_now()
    fold_tags = _common_tags(
        state["git_state"], state["env_state"], state["receipt"], "fold", created_at
    )
    fold_tags.update({
        "baseline_tracking.parent_run_id": state["parent_run_id"],
        "baseline_tracking.fold": fold_label,
    })
    _check_tags(fold_tags)
    run_name = f"fold-{fold_label}"
    fold_params = {"fold": fold_label}
    child_id = None
    with mlflow.start_run(
        experiment_id=state["experiment_id"], run_name=run_name, nested=True,
        tags=fold_tags, description=FOLD_DESCRIPTION, log_system_metrics=False,
    ) as run:
        child_id = run.info.run_id
        state["fold_run_id"] = child_id
        state["target_run_id"] = child_id
        try:
            mlflow.log_param("fold", fold_label)
            yield child_id
        finally:
            state["fold_run_id"] = None
            state["target_run_id"] = state["parent_run_id"]
    _verify_run(
        state["client"], child_id, state["experiment_id"], run_name,
        FOLD_DESCRIPTION, fold_params, fold_tags, [],
        state["expected_metrics"].get(child_id, {}),
        state["expected_artifacts"].get(child_id, []),
        state["parent_run_id"],
    )


def log_results(metrics, artifacts=()):
    """Log explicit scalar metrics and aggregate plots/tables to current run."""
    state = _STATE.get()
    if state is None:
        raise RuntimeError("log_results() requires an active baseline_run() or fold_run().")
    active = mlflow.active_run()
    if active is None or active.info.run_id != state["target_run_id"]:
        raise RuntimeError("active MLflow run does not match the tracking context.")
    clean_metrics = _flat_metrics(metrics)
    target_id = state["target_run_id"]
    destinations = state["artifact_destinations"].setdefault(target_id, set())
    artifact_records = _artifact_paths(
        artifacts, state["registered_paths"], destinations
    )
    if not clean_metrics and not artifact_records:
        raise ValueError("log_results() requires at least one metric or artifact.")
    if clean_metrics:
        mlflow.log_metrics(clean_metrics)
        state["expected_metrics"].setdefault(target_id, {}).update(clean_metrics)
    for record in artifact_records:
        mlflow.log_artifact(str(record["path"]), artifact_path=record["artifact_path"])
        destinations.add(record["destination"])
        state["expected_artifacts"].setdefault(target_id, []).append(
            record["destination"]
        )
