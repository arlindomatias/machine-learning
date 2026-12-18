#!/usr/bin/env python3
"""Minimal smoke test for the local BBB_permeability MLflow tracking server.

This script logs only synthetic smoke metadata (no scientific data) and verifies
the logged run and artifact through both the MLflow client and the tracking
server UI REST API. It is intended to run with the isolated ``tracking`` Conda
environment and the server bound to loopback.

Examples:
    python tracking_smoke.py log
    python tracking_smoke.py verify --run-id <run_id>
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import mlflow
from mlflow import MlflowClient

EXPERIMENT_NAME = "mlops-tracking-smoke"
SMOKE_MARKER = "phase-0-tracking-smoke"
ARTIFACT_DIR = "smoke"
ARTIFACT_NAME = "smoke_artifact.json"
ARTIFACT_RELATIVE_PATH = f"{ARTIFACT_DIR}/{ARTIFACT_NAME}"
DEFAULT_TRACKING_URI = "http://127.0.0.1:5000"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def default_state_dir() -> Path:
    data_root = os.environ.get("DATA")
    if not data_root:
        raise SystemExit("ERROR: DATA is not set; export DATA or pass --state-dir.")
    return Path(data_root) / "BBB_permeability" / "mlflow" / "smoke"


def tracking_uri_from_args(args: argparse.Namespace) -> str:
    uri = args.tracking_uri or os.environ.get("MLFLOW_TRACKING_URI") or DEFAULT_TRACKING_URI
    return uri.rstrip("/")


def require_loopback_uri(uri: str) -> None:
    parsed = urllib.parse.urlparse(uri)
    if parsed.scheme != "http" or parsed.hostname not in LOOPBACK_HOSTS:
        raise SystemExit(
            f"ERROR: refusing non-loopback tracking URI {uri!r}; expected http://127.0.0.1:<port>"
        )


def http_request(
    url: str, method: str = "GET", payload: dict | None = None, timeout: float = 20.0
) -> tuple[int, dict[str, str], bytes]:
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        body = exc.read()[:500]
        raise RuntimeError(f"HTTP {exc.code} for {method} {url}: {body!r}") from exc


def rest_json(
    base_uri: str,
    path: str,
    params: dict | None = None,
    method: str = "GET",
    payload: dict | None = None,
) -> dict:
    url = base_uri + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    status, _headers, body = http_request(url, method=method, payload=payload)
    if status != 200:
        raise RuntimeError(f"expected HTTP 200 from {url}, got {status}")
    return json.loads(body.decode("utf-8"))


def run_payload_path(artifact_uri: str, relative_path: str) -> str:
    prefix = "mlflow-artifacts:/"
    if not artifact_uri.startswith(prefix):
        raise RuntimeError(f"unexpected proxied artifact URI: {artifact_uri!r}")
    base_path = artifact_uri[len(prefix) :].strip("/")
    return f"{base_path}/{relative_path.lstrip('/')}"


def artifact_download_url(base_uri: str, artifact_uri: str, relative_path: str) -> str:
    full_path = run_payload_path(artifact_uri, relative_path)
    return (
        f"{base_uri}/api/2.0/mlflow-artifacts/artifacts/"
        + urllib.parse.quote(full_path, safe="/")
    )


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def manifest_path(state_dir: Path, run_id: str) -> Path:
    return state_dir / f"smoke_{run_id}.json"


def log_smoke(args: argparse.Namespace) -> dict:
    os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")
    uri = tracking_uri_from_args(args)
    require_loopback_uri(uri)
    state_dir = Path(args.state_dir) if args.state_dir else default_state_dir()
    state_dir.mkdir(parents=True, exist_ok=True)

    client = MlflowClient(tracking_uri=uri)
    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        experiment_id = client.create_experiment(
            EXPERIMENT_NAME,
            tags={"purpose": "smoke-test", "scientific_data": "false"},
        )
    else:
        if experiment.lifecycle_stage != "active":
            raise SystemExit(
                f"ERROR: experiment {EXPERIMENT_NAME!r} exists but is not active "
                f"(lifecycle_stage={experiment.lifecycle_stage!r})."
            )
        experiment_id = experiment.experiment_id

    timestamp = dt.datetime.now(dt.timezone.utc)
    logged_at_utc = timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")
    run_name = f"smoke-{timestamp.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    expected_tags = {
        "purpose": "smoke-test",
        "scientific_data": "false",
        "phase": "0",
        "script": "scripts/mlops/tracking_smoke.py",
    }
    expected_params = {
        "smoke_marker": SMOKE_MARKER,
        "artifact_format": "json",
    }
    expected_metrics = {"smoke_score": 1.0}

    run = client.create_run(
        experiment_id=experiment_id,
        run_name=run_name,
        tags={**expected_tags, "mlflow.note.content": "Synthetic tracking smoke test; no scientific data."},
    )
    run_id = run.info.run_id

    for key, value in expected_params.items():
        client.log_param(run_id, key, value, synchronous=True)
    for key, value in expected_metrics.items():
        client.log_metric(run_id, key, value, synchronous=True)

    artifact_content = {
        "schema": 1,
        "purpose": "mlflow-tracking-smoke",
        "scientific_data": False,
        "phase": "0",
        "run_id": run_id,
        "smoke_marker": SMOKE_MARKER,
        "value": 42,
        "logged_at_utc": logged_at_utc,
    }
    artifact_bytes = (json.dumps(artifact_content, indent=2, sort_keys=True) + "\n").encode("utf-8")
    artifact_sha256 = sha256_bytes(artifact_bytes)

    with tempfile.TemporaryDirectory(prefix=".tracking-smoke-", dir=state_dir) as tmp_dir:
        local_artifact = Path(tmp_dir) / ARTIFACT_NAME
        local_artifact.write_bytes(artifact_bytes)
        client.log_artifact(run_id, str(local_artifact), artifact_path=ARTIFACT_DIR)
    client.set_terminated(run_id, status="FINISHED")

    finished_run = client.get_run(run_id)
    manifest = {
        "schema_version": 1,
        "tracking_uri": uri,
        "ui_run_url": f"{uri}/#/experiments/{experiment_id}/runs/{run_id}",
        "experiment_name": EXPERIMENT_NAME,
        "experiment_id": experiment_id,
        "run_name": run_name,
        "run_id": run_id,
        "artifact_relative_path": ARTIFACT_RELATIVE_PATH,
        "artifact_uri": finished_run.info.artifact_uri,
        "artifact_sha256": artifact_sha256,
        "artifact_size": len(artifact_bytes),
        "artifact_content": artifact_content,
        "expected_params": expected_params,
        "expected_metrics": expected_metrics,
        "expected_tags": expected_tags,
        "logged_at_utc": logged_at_utc,
    }
    manifest_file = manifest_path(state_dir, run_id)
    write_json(manifest_file, manifest)
    return {
        "ok": True,
        "command": "log",
        "tracking_uri": uri,
        "run_id": run_id,
        "run_name": run_name,
        "experiment_id": experiment_id,
        "experiment_name": EXPERIMENT_NAME,
        "ui_run_url": manifest["ui_run_url"],
        "artifact_relative_path": ARTIFACT_RELATIVE_PATH,
        "artifact_sha256": artifact_sha256,
        "artifact_size": len(artifact_bytes),
        "manifest_file": str(manifest_file),
        "logged_at_utc": logged_at_utc,
    }


def verify_smoke(args: argparse.Namespace) -> dict:
    state_dir = Path(args.state_dir) if args.state_dir else default_state_dir()
    if args.manifest:
        manifest_file = Path(args.manifest)
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    elif args.run_id:
        manifest_file = manifest_path(state_dir, args.run_id)
        if not manifest_file.is_file():
            raise SystemExit(f"ERROR: smoke manifest not found: {manifest_file}")
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    else:
        raise SystemExit("ERROR: verify requires --run-id or --manifest.")

    uri = (args.tracking_uri or manifest["tracking_uri"]).rstrip("/")
    require_loopback_uri(uri)
    run_id = manifest["run_id"]
    experiment_id = manifest["experiment_id"]
    artifact_rel_path = manifest["artifact_relative_path"]
    expected_artifact_sha = manifest["artifact_sha256"]
    expected_artifact_size = manifest["artifact_size"]
    expected_artifact_content = manifest["artifact_content"]
    expected_params = manifest["expected_params"]
    expected_metrics = manifest["expected_metrics"]
    expected_tags = manifest["expected_tags"]

    checks: list[dict] = []
    client_artifact_bytes: dict[str, bytes | None] = {"bytes": None}

    def check(name: str, func) -> None:
        try:
            detail = func()
            checks.append({"name": name, "ok": True, "detail": detail})
        except Exception as exc:  # noqa: BLE001 - report every check failure
            checks.append({"name": name, "ok": False, "detail": f"{type(exc).__name__}: {exc}"})

    try:
        client = MlflowClient(tracking_uri=uri)
        client_run = client.get_run(run_id)
        client_experiment = client.get_experiment(experiment_id)
    except Exception as exc:  # noqa: BLE001
        summary = {
            "ok": False,
            "command": "verify",
            "error": f"client setup failed: {type(exc).__name__}: {exc}",
            "tracking_uri": uri,
            "run_id": run_id,
            "verified_at_utc": utc_now(),
            "checks": checks,
        }
        write_json(manifest_file.parent / f"smoke_verify_{run_id}.json", summary)
        return summary

    def check_client_run() -> dict:
        assert client_run.info.run_id == run_id, "run_id mismatch"
        assert client_run.info.experiment_id == experiment_id, "experiment_id mismatch"
        assert client_run.info.run_name == manifest["run_name"], "run_name mismatch"
        assert client_run.info.status == "FINISHED", f"status={client_run.info.status}"
        assert client_run.info.lifecycle_stage == "active", (
            f"lifecycle_stage={client_run.info.lifecycle_stage}"
        )
        assert client_run.info.artifact_uri == manifest["artifact_uri"], "artifact_uri mismatch"
        return {
            "run_id": client_run.info.run_id,
            "experiment_id": client_run.info.experiment_id,
            "run_name": client_run.info.run_name,
            "status": client_run.info.status,
            "artifact_uri": client_run.info.artifact_uri,
        }

    def check_client_params() -> dict:
        actual = dict(client_run.data.params)
        assert actual == expected_params, f"params={actual!r} expected={expected_params!r}"
        return actual

    def check_client_metrics() -> dict:
        actual = dict(client_run.data.metrics)
        assert set(actual) == set(expected_metrics), f"metric keys={sorted(actual)}"
        for key, expected in expected_metrics.items():
            assert math.isclose(float(actual[key]), float(expected), rel_tol=0.0, abs_tol=1e-12), (
                f"metric {key}={actual[key]!r} expected={expected!r}"
            )
        return actual

    def check_client_tags() -> dict:
        actual = dict(client_run.data.tags)
        for key, value in {**expected_tags, **{"mlflow.note.content": "Synthetic tracking smoke test; no scientific data."}}.items():
            assert actual.get(key) == value, (
                f"tag {key}={actual.get(key)!r} expected={value!r}"
            )
        return {key: actual[key] for key in expected_tags}

    def check_client_experiment() -> dict:
        assert client_experiment.experiment_id == experiment_id, "experiment_id mismatch"
        assert client_experiment.name == EXPERIMENT_NAME, f"name={client_experiment.name!r}"
        assert client_experiment.lifecycle_stage == "active", (
            f"lifecycle_stage={client_experiment.lifecycle_stage}"
        )
        return {
            "experiment_id": client_experiment.experiment_id,
            "name": client_experiment.name,
            "artifact_location": client_experiment.artifact_location,
        }

    def check_client_artifacts() -> dict:
        root_files = client.list_artifacts(run_id)
        assert any(f.path == ARTIFACT_DIR and f.is_dir for f in root_files), (
            f"artifact dir {ARTIFACT_DIR!r} missing: {[(f.path, f.is_dir) for f in root_files]}"
        )
        files = client.list_artifacts(run_id, ARTIFACT_DIR)
        paths = [f.path for f in files]
        assert paths == [artifact_rel_path], f"artifact paths={paths!r}"
        file_info = files[0]
        assert not file_info.is_dir, "artifact is unexpectedly a directory"
        assert file_info.file_size == expected_artifact_size, (
            f"file_size={file_info.file_size} expected={expected_artifact_size}"
        )
        return {"paths": paths, "file_size": file_info.file_size}

    def check_client_download() -> dict:
        with tempfile.TemporaryDirectory(prefix=".tracking-verify-", dir=state_dir) as tmp_dir:
            local_path = Path(client.download_artifacts(run_id, artifact_rel_path, tmp_dir))
            data = local_path.read_bytes()
        assert sha256_bytes(data) == expected_artifact_sha, "sha256 mismatch"
        assert len(data) == expected_artifact_size, f"size={len(data)}"
        assert json.loads(data.decode("utf-8")) == expected_artifact_content, (
            "artifact JSON content mismatch"
        )
        client_artifact_bytes["bytes"] = data
        return {"sha256": expected_artifact_sha, "size": len(data)}

    def check_health() -> dict:
        status, _headers, body = http_request(uri + "/health")
        assert status == 200, f"status={status}"
        assert body.strip() == b"OK", f"body={body!r}"
        return {"status": status, "body": body.decode("utf-8")}

    def check_version() -> dict:
        status, _headers, body = http_request(uri + "/version")
        assert status == 200, f"status={status}"
        version = body.decode("utf-8").strip()
        assert version == mlflow.__version__, (
            f"server version={version!r} client={mlflow.__version__!r}"
        )
        return {"version": version}

    def check_ui_root() -> dict:
        status, headers, body = http_request(uri + "/")
        content_type = headers.get("Content-Type", headers.get("content-type", ""))
        assert status == 200, f"status={status}"
        assert "text/html" in content_type, f"Content-Type={content_type!r}"
        assert b'<div id="root"' in body, "MLflow UI root element not found"
        assert b"<title>MLflow</title>" in body, "MLflow UI title not found"
        return {"status": status, "content_type": content_type, "bytes": len(body)}

    def check_rest_experiment() -> dict:
        payload = rest_json(
            uri, "/api/2.0/mlflow/experiments/get", params={"experiment_id": experiment_id}
        )
        rest_experiment = payload["experiment"]
        assert rest_experiment["experiment_id"] == client_experiment.experiment_id, (
            "experiment_id mismatch"
        )
        assert rest_experiment["name"] == client_experiment.name, "name mismatch"
        assert rest_experiment["lifecycle_stage"] == client_experiment.lifecycle_stage, (
            "lifecycle_stage mismatch"
        )
        assert rest_experiment["artifact_location"] == client_experiment.artifact_location, (
            "artifact_location mismatch"
        )
        return {
            "experiment_id": rest_experiment["experiment_id"],
            "name": rest_experiment["name"],
        }

    def check_rest_run() -> dict:
        payload = rest_json(
            uri, "/api/2.0/mlflow/runs/get", params={"run_id": run_id}
        )
        rest_run = payload["run"]
        rest_info = rest_run["info"]
        rest_data = rest_run["data"]
        rest_run_id = rest_info.get("run_id") or rest_info.get("run_uuid")
        assert rest_run_id == client_run.info.run_id, "run_id mismatch"
        assert rest_info["experiment_id"] == client_run.info.experiment_id, (
            "experiment_id mismatch"
        )
        assert rest_info["status"] == client_run.info.status, "status mismatch"
        assert rest_info["lifecycle_stage"] == client_run.info.lifecycle_stage, (
            "lifecycle_stage mismatch"
        )
        assert rest_info["artifact_uri"] == client_run.info.artifact_uri, (
            "artifact_uri mismatch"
        )
        assert rest_info.get("run_name") == client_run.info.run_name, "run_name mismatch"
        rest_params = {p["key"]: p["value"] for p in rest_data.get("params", [])}
        rest_metrics = {m["key"]: float(m["value"]) for m in rest_data.get("metrics", [])}
        rest_tags = {t["key"]: t["value"] for t in rest_data.get("tags", [])}
        assert rest_params == dict(client_run.data.params), (
            f"params REST={rest_params!r} client={dict(client_run.data.params)!r}"
        )
        assert set(rest_metrics) == set(client_run.data.metrics), (
            f"metric keys REST={sorted(rest_metrics)} client={sorted(client_run.data.metrics)}"
        )
        for key, value in client_run.data.metrics.items():
            assert math.isclose(rest_metrics[key], float(value), rel_tol=0.0, abs_tol=1e-12), (
                f"metric {key} REST={rest_metrics[key]!r} client={value!r}"
            )
        assert rest_tags == dict(client_run.data.tags), (
            f"tags REST={rest_tags!r} client={dict(client_run.data.tags)!r}"
        )
        return {
            "run_id": rest_run_id,
            "status": rest_info["status"],
            "params": rest_params,
            "metrics": rest_metrics,
        }

    def check_rest_search() -> dict:
        payload = rest_json(
            uri,
            "/api/2.0/mlflow/runs/search",
            method="POST",
            payload={"experiment_ids": [experiment_id], "max_results": 1000},
        )
        matching = [
            run
            for run in payload.get("runs", [])
            if (run.get("info", {}).get("run_id") or run.get("info", {}).get("run_uuid"))
            == run_id
        ]
        assert len(matching) == 1, f"expected 1 matching run, found {len(matching)}"
        found = matching[0]
        assert found["info"]["status"] == "FINISHED", f"status={found['info']['status']!r}"
        metrics = {m["key"]: float(m["value"]) for m in found["data"].get("metrics", [])}
        assert metrics == expected_metrics, f"metrics={metrics!r}"
        return {"matching_runs": len(matching), "status": found["info"]["status"]}

    def check_rest_artifact_list() -> dict:
        payload = rest_json(
            uri,
            "/api/2.0/mlflow/artifacts/list",
            params={"run_id": run_id, "path": ARTIFACT_DIR},
        )
        rest_files = {
            f["path"]: {"is_dir": bool(f.get("is_dir", False)), "file_size": f.get("file_size")}
            for f in payload.get("files", [])
        }
        client_files = {
            f.path: {"is_dir": bool(f.is_dir), "file_size": f.file_size}
            for f in client.list_artifacts(run_id, ARTIFACT_DIR)
        }
        assert rest_files == client_files, (
            f"files REST={rest_files!r} client={client_files!r}"
        )
        return {"files": rest_files}

    def check_rest_artifact_download() -> dict:
        url = artifact_download_url(uri, manifest["artifact_uri"], artifact_rel_path)
        status, _headers, data = http_request(url)
        assert status == 200, f"status={status}"
        assert sha256_bytes(data) == expected_artifact_sha, "sha256 mismatch"
        assert len(data) == expected_artifact_size, f"size={len(data)}"
        assert json.loads(data.decode("utf-8")) == expected_artifact_content, (
            "artifact JSON content mismatch"
        )
        if client_artifact_bytes["bytes"] is not None:
            assert data == client_artifact_bytes["bytes"], "REST bytes differ from client bytes"
        return {"url": url, "status": status, "sha256": expected_artifact_sha, "size": len(data)}

    def check_legacy_get_artifact() -> dict:
        url = uri + "/get-artifact?" + urllib.parse.urlencode(
            {"run_id": run_id, "path": artifact_rel_path}
        )
        status, _headers, data = http_request(url)
        assert status == 200, f"status={status}"
        assert sha256_bytes(data) == expected_artifact_sha, "sha256 mismatch"
        assert json.loads(data.decode("utf-8")) == expected_artifact_content, (
            "artifact JSON content mismatch"
        )
        return {"url": url, "status": status, "sha256": expected_artifact_sha}

    check("client_get_run", check_client_run)
    check("client_params", check_client_params)
    check("client_metrics", check_client_metrics)
    check("client_tags", check_client_tags)
    check("client_get_experiment", check_client_experiment)
    check("client_artifact_list", check_client_artifacts)
    check("client_artifact_download", check_client_download)
    check("rest_health", check_health)
    check("rest_version", check_version)
    check("rest_ui_root_html", check_ui_root)
    check("rest_experiment_matches_client", check_rest_experiment)
    check("rest_run_matches_client", check_rest_run)
    check("rest_search_finds_run", check_rest_search)
    check("rest_artifact_list_matches_client", check_rest_artifact_list)
    check("rest_artifact_download_matches_client", check_rest_artifact_download)
    check("rest_legacy_get_artifact_matches", check_legacy_get_artifact)

    summary = {
        "ok": all(item["ok"] for item in checks),
        "command": "verify",
        "tracking_uri": uri,
        "ui_run_url": manifest["ui_run_url"],
        "experiment_id": experiment_id,
        "run_id": run_id,
        "artifact_relative_path": artifact_rel_path,
        "artifact_uri": manifest["artifact_uri"],
        "artifact_sha256": expected_artifact_sha,
        "artifact_size": expected_artifact_size,
        "verified_at_utc": utc_now(),
        "checks_passed": sum(1 for item in checks if item["ok"]),
        "checks_total": len(checks),
        "checks": checks,
    }
    summary_file = manifest_file.parent / f"smoke_verify_{run_id}.json"
    write_json(summary_file, summary)
    summary["verification_file"] = str(summary_file)
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Log or verify a synthetic MLflow tracking smoke run."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    log_parser = subparsers.add_parser("log", help="Create and log a synthetic smoke run.")
    log_parser.add_argument("--tracking-uri", default=None)
    log_parser.add_argument("--state-dir", default=None)

    verify_parser = subparsers.add_parser(
        "verify", help="Verify a logged smoke run via client and UI REST endpoints."
    )
    verify_parser.add_argument("--tracking-uri", default=None)
    verify_parser.add_argument("--state-dir", default=None)
    verify_parser.add_argument("--run-id", default=None)
    verify_parser.add_argument("--manifest", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "log":
            result = log_smoke(args)
        else:
            result = verify_smoke(args)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            print(json.dumps({"ok": False, "command": args.command, "error": str(exc)}, indent=2), file=sys.stderr)
            return 1
        return 0
    except Exception as exc:  # noqa: BLE001
        print(
            json.dumps(
                {"ok": False, "command": args.command, "error": f"{type(exc).__name__}: {exc}"},
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
