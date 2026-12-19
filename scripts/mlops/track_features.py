#!/usr/bin/env python3
"""Metadata-only MLflow lineage for one feature representation per Snakemake run.

Named interface: inputs matrix, index, provenance (list), lineage; params
tracking_uri, experiment, representation, feature_params (optional run_name,
repo_root); output receipt; log[0]. Files are hashed and registered as MLflow
dataset metadata only: the matrix format and contents are never parsed, and no
rows, feature values, identifiers, or artifacts are uploaded. Loopback HTTP only.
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
from collections.abc import Mapping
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
    "matrix": "feature_matrix",
    "index": "row_index",
    "provenance": "provenance",
    "lineage": "dataset_lineage_receipt",
}
INPUT_FIELDS = ("kind", "context", "name", "path", "source_type", "source",
                "sha256", "dataset_digest", "size_bytes")
DESCRIPTION = ("Metadata-only feature lineage tracking for one representation; "
               "no matrix values, rows, identifiers, secrets, or artifacts uploaded.")
MAX_PARAM_KEY = 250
MAX_PARAM_VALUE = 6000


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
    if value is None:
        raise SystemExit(f"ERROR: {label} is required.")
    raw = [value] if isinstance(value, (str, os.PathLike)) else list(value)
    found = [Path(str(item)).expanduser().resolve() for item in raw]
    expected = "exactly one existing file" if single else "existing files"
    if not found or (single and len(found) != 1) or any(not p.is_file() for p in found):
        raise SystemExit(f"ERROR: {label} must contain {expected}.")
    return found


def needed(obj, name, label):
    value = getattr(obj, name, None)
    if value is None:
        raise SystemExit(f"ERROR: {label}.{name} is required.")
    return value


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


def flatten_feature_params(raw):
    if not isinstance(raw, Mapping) or not raw:
        raise SystemExit("ERROR: params.feature_params must be a non-empty mapping.")
    flattened = {}

    def walk(prefix, value):
        if isinstance(value, Mapping):
            if not value:
                flattened[prefix] = "{}"
                return
            for key, item in value.items():
                key = str(key).strip()
                if not key:
                    raise SystemExit("ERROR: params.feature_params contains an empty key.")
                walk(f"{prefix}.{key}" if prefix else key, item)
            return
        if isinstance(value, str):
            text = value
        elif value is None or isinstance(value, (bool, list, tuple, dict)):
            text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        else:
            text = str(value)
        if len(prefix) > MAX_PARAM_KEY - len("feature."):
            raise SystemExit(f"ERROR: feature parameter key too long: {prefix!r}")
        if len(text) > MAX_PARAM_VALUE:
            raise SystemExit(f"ERROR: feature parameter value too long for {prefix!r}")
        flattened[prefix] = text

    for key, value in raw.items():
        key = str(key).strip()
        if not key:
            raise SystemExit("ERROR: params.feature_params contains an empty key.")
        walk(key, value)
    if not flattened:
        raise SystemExit("ERROR: params.feature_params produced no parameters.")
    return flattened


def build_inputs(specs, repo_root, representation):
    seen, records = {}, []
    for kind, path in specs:
        if path in seen:
            raise SystemExit(f"ERROR: duplicate input path ({seen[path]} and {kind}): {path}")
        seen[path] = kind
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
                "feature.representation": representation,
            },
        })
    return records


def parse_lineage(path, sha256):
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"ERROR: cannot parse lineage receipt {path}: {exc}") from exc
    if (
        not isinstance(document, dict) or document.get("ok") is not True
        or document.get("schema_version") != 1
        or document.get("uploads") != "metadata_only"
    ):
        raise SystemExit(
            "ERROR: input.lineage must be a successful metadata-only schema_version=1 "
            "dataset_tracking receipt."
        )
    run_id = document.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        raise SystemExit("ERROR: input.lineage receipt has no non-empty run_id.")
    return {
        "receipt_path": str(path), "receipt_sha256": sha256, "run_id": run_id.strip(),
        "experiment_id": str(document.get("experiment_id") or "").strip(),
        "experiment": str(document.get("experiment") or "").strip(),
        "tracking_uri": str(document.get("tracking_uri") or "").strip(),
        "schema_version": 1,
    }


def verify_run(client, run_id, experiment_id, run_name, expected_params,
               expected_tags, inputs):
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
        "run_name_matches": run.info.run_name == run_name,
        "params_match": run.data.params == expected_params,
        "run_tags_match": all(run.data.tags.get(k) == v for k, v in expected_tags.items()),
        "description_matches": run.data.tags.get("mlflow.note.content") == DESCRIPTION,
        "no_metrics_logged": run.data.metrics == {},
        "dataset_inputs_match": matched,
        "no_artifacts_uploaded": client.list_artifacts(run_id) == [],
    }
    if not all(checks.values()):
        failed = [name for name, passed in checks.items() if not passed]
        raise SystemExit(f"ERROR: post-log retrieval verification failed: {failed}")
    return run, {
        "method": "MlflowClient.get_run", "ok": True, "verified_at_utc": utc_now(),
        "checks": checks, "params_retrieved": len(run.data.params),
        "tags_retrieved": len(run.data.tags),
        "dataset_inputs_retrieved": len(got),
    }


def setup_logging(path):
    path = Path(str(path)).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(path, encoding="utf-8")], force=True,
    )
    return logging.getLogger("feature_tracking"), path


def main():
    sm = snakemake
    if not getattr(sm, "log", None):
        raise SystemExit("ERROR: log[0] is required.")
    log, log_path = setup_logging(sm.log[0])
    try:
        tracking_uri = validate_uri(needed(sm.params, "tracking_uri", "params"))
        experiment = str(needed(sm.params, "experiment", "params")).strip()
        if not experiment:
            raise SystemExit("ERROR: params.experiment must not be empty.")
        representation = str(needed(sm.params, "representation", "params")).strip()
        if not representation or len(representation) > 250:
            raise SystemExit("ERROR: params.representation must be a non-empty short string.")
        feature_params = flatten_feature_params(
            needed(sm.params, "feature_params", "params")
        )
        receipt_path = Path(str(needed(sm.output, "receipt", "output"))).expanduser().resolve()
        repo_root, git_state = repo_state(getattr(sm.params, "repo_root", None))

        matrix_path = paths(needed(sm.input, "matrix", "input"), "input.matrix", True)[0]
        index_path = paths(needed(sm.input, "index", "input"), "input.index", True)[0]
        lineage_path = paths(needed(sm.input, "lineage", "input"), "input.lineage", True)[0]
        provenance_paths = paths(getattr(sm.input, "provenance", None),
                                 "input.provenance", False)
        specs = [("matrix", matrix_path), ("index", index_path)]
        specs += [("provenance", path) for path in provenance_paths]
        specs += [("lineage", lineage_path)]

        log.info("Tracking metadata-only feature lineage: representation=%s experiment=%s uri=%s",
                 representation, experiment, tracking_uri)
        inputs = build_inputs(specs, repo_root, representation)
        if receipt_path in {Path(item["path"]) for item in inputs}:
            raise SystemExit(f"ERROR: receipt path cannot also be an input: {receipt_path}")

        lineage_item = next(item for item in inputs if item["kind"] == "lineage")
        lineage_info = parse_lineage(lineage_path, lineage_item["sha256"])
        matrix_item = next(item for item in inputs if item["kind"] == "matrix")
        index_item = next(item for item in inputs if item["kind"] == "index")
        provenance_count = sum(item["kind"] == "provenance" for item in inputs)

        logged_params = {"representation": representation}
        for key, value in feature_params.items():
            logged_params[f"feature.{key}"] = value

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
            run_name = f"feature-{representation}-{stamp}-{uuid.uuid4().hex[:8]}"
        if len(run_name) > 250:
            raise SystemExit("ERROR: run_name exceeds MLflow limit (250).")

        run_tags = {
            "feature_tracking.schema_version": "1",
            "feature_tracking.purpose": "feature-lineage",
            "feature_tracking.data_uploaded": "false",
            "feature_tracking.script": "scripts/mlops/track_features.py",
            "feature_tracking.created_at_utc": created_at,
            "feature.representation": representation,
            "feature.matrix_sha256": matrix_item["sha256"],
            "feature.matrix_size_bytes": str(matrix_item["size_bytes"]),
            "feature.index_sha256": index_item["sha256"],
            "feature.index_size_bytes": str(index_item["size_bytes"]),
            "feature.provenance_count": str(provenance_count),
            "source.dataset_run_id": lineage_info["run_id"],
            "source.dataset_receipt_sha256": lineage_info["receipt_sha256"],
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
        for tag, value in (
            ("source.dataset_experiment_id", lineage_info["experiment_id"]),
            ("source.dataset_experiment", lineage_info["experiment"]),
            ("source.dataset_tracking_uri", lineage_info["tracking_uri"]),
        ):
            if value:
                run_tags[tag] = value
        if len(git_state["status_porcelain_json"]) <= 6000:
            run_tags["git.status_porcelain"] = git_state["status_porcelain_json"]

        mlflow.set_tracking_uri(tracking_uri)
        client = MlflowClient(tracking_uri=tracking_uri)
        upstream = client.get_run(lineage_info["run_id"])
        if (upstream.info.status != "FINISHED" or upstream.info.lifecycle_stage != "active"
                or upstream.info.experiment_id != lineage_info["experiment_id"]):
            raise SystemExit("ERROR: upstream dataset run is inactive or inconsistent.")
        experiment_id = mlflow.set_experiment(experiment).experiment_id
        client.set_experiment_tag(experiment_id, "purpose", "feature-tracking")

        with mlflow.start_run(experiment_id=experiment_id, run_name=run_name,
                              tags=run_tags, description=DESCRIPTION) as run:
            run_id = run.info.run_id
            mlflow.log_params(logged_params)
            for item in inputs:
                mlflow.log_input(item["dataset"], context=item["context"],
                                 tags=item["input_tags"])
        log.info("Logged run_id=%s representation=%s with %d metadata-only inputs and %d params",
                 run_id, representation, len(inputs), len(logged_params))

        retrieved, verification = verify_run(
            client, run_id, experiment_id, run_name, logged_params, run_tags, inputs
        )
        log.info("Retrieved and verified run_id=%s: %s", run_id, verification["checks"])
        ui_url = f"{tracking_uri}/#/experiments/{experiment_id}/runs/{run_id}"
        receipt = {
            "schema_version": 1, "ok": True, "created_at_utc": created_at,
            "tracking_uri": tracking_uri, "experiment": experiment,
            "experiment_id": experiment_id, "run_id": run_id, "run_name": run_name,
            "representation": representation, "status": retrieved.info.status,
            "ui_run_url": ui_url, "uploads": "metadata_only",
            "feature_params": feature_params, "logged_params": logged_params,
            "inputs": [{key: item[key] for key in INPUT_FIELDS} for item in inputs],
            "source_dataset": lineage_info,
            "git": {key: git_state[key] for key in
                    ("commit", "branch", "dirty", "status_sha256", "status_porcelain")},
            "environment": env_state, "verification": verification,
        }
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = receipt_path.with_name(f".{receipt_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
        os.replace(tmp, receipt_path)
        log.info("Wrote receipt %s (logs: %s)", receipt_path, log_path)
        print(json.dumps({
            "ok": True, "receipt": str(receipt_path), "run_id": run_id,
            "experiment_id": experiment_id, "representation": representation,
            "ui_run_url": ui_url, "inputs": len(inputs),
            "params": len(logged_params), "verification": verification["checks"],
        }, sort_keys=True))
    except SystemExit as exc:
        log.error("%s", exc)
        raise


main()
