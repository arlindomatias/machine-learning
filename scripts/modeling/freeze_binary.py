"""Fit the approved binary procedure once, without accessing evaluation data."""

import hashlib
import logging
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import mlflow
import numpy as np
import pandas as pd
import sklearn
import yaml
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from frozen_svm import fit_final
from paired_brier import read_development, scaffold_components


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_artifact(run_id, path):
    with TemporaryDirectory() as tmp:
        copy = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=Path(path).name,
                                                   dst_path=tmp)
        if digest(copy) != digest(path):
            raise ValueError(f"MLflow artifact mismatch: {path}")


def main(sm):
    policy = yaml.safe_load(Path(sm.input.policy).read_text())["binary_freeze"]
    if policy != sm.params.policy:
        raise ValueError("Policy overrides are not permitted")
    tags = {f"sha256.{k}": digest(v) for k, v in sm.input.items() if k != "matrices"}
    for name, expected in policy["digests"].items():
        if tags[f"sha256.{name}"] != expected:
            raise ValueError(f"Frozen input changed: {name}")
    frozen = yaml.safe_load(Path(sm.input.frozen).read_text())["frozen_baselines"]
    settings = yaml.safe_load(Path(sm.input.search).read_text())["nested"]
    for name in ("development", "index"):
        if tags[f"sha256.{name}"] != frozen[name]:
            raise ValueError(f"Unexpected {name} digest")
    matrices = {}
    for name, path in zip(sm.params.matrix_names, sm.input.matrices, strict=True):
        tags[f"sha256.{name}"] = digest(path)
        if tags[f"sha256.{name}"] != frozen["matrices"][name]:
            raise ValueError(f"Changed matrix: {name}")
        matrices[name] = np.load(path, mmap_mode="r")
    if set(matrices) != set(frozen["matrices"]):
        raise ValueError("All structural representations are required for grouping")
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False,
                        usecols=["structure_id", "row_index", "related_form_group_id", "scaffold_id"])
    groups = scaffold_components(dev, index, matrices.values())
    if (len(dev) != policy["expected_rows"] or len(np.unique(groups)) != policy["expected_groups"]
            or dev.groupby(groups).scaffold_fold.nunique().max() != 1):
        raise ValueError("Development structure groups changed")
    x = matrices[policy["representation"]][dev.row_index.to_numpy()]
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(policy["shortlist_run"])
    if (source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
            or source.info.experiment_id != exp.experiment_id):
        raise ValueError("Missing reviewed shortlist run")
    check_artifact(source.info.run_id, sm.input.comparison)
    tags["source.shortlist"] = source.info.run_id
    tags["git.commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tags["git.dirty"] = str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower()
    with mlflow.start_run(run_name=policy["version"], experiment_id=exp.experiment_id, tags=tags) as run:
        model, details = fit_final(x, dev.y.to_numpy(), groups, settings)
        svc = model.calibrated_classifiers_[0].estimator.named_steps["model"]
        if (model.method != policy["calibration"] or svc.kernel != policy["kernel"]
                or list(model.classes_) != [0, 1] or model.ensemble is not False
                or details["selected_params"] != {"C": svc.C, "gamma": svc.gamma}):
            raise ValueError("Fitted estimator differs from policy or selection record")
        joblib.dump(model, sm.output.estimator, compress=3)
        restored = joblib.load(sm.output.estimator)
        before, after = model.predict_proba(x), restored.predict_proba(x)
        if not np.isfinite(before).all() or not np.array_equal(before, after):
            raise ValueError("Serialized probability parity failed")
        record = {k: v for k, v in policy.items() if k != "digests"}
        record.update(details["selected_params"], seed=details["seed"], sklearn=sklearn.__version__,
                      run_id=run.info.run_id, estimator_sha256=digest(sm.output.estimator),
                      policy_sha256=tags["sha256.policy"], development_sha256=frozen["development"],
                      matrix_sha256=frozen["matrices"][policy["representation"]])
        pd.DataFrame([record]).to_csv(sm.output.manifest, sep="\t", index=False)
        mlflow.log_params(record)
        mlflow.log_dict(details, "development_search.json")
        mlflow.log_metric("serialization_max_abs_error", float(np.max(np.abs(before - after))))
        for path in (sm.input.policy, sm.output.manifest, sm.output.estimator):
            mlflow.log_artifact(path)
            check_artifact(run.info.run_id, path)
    if mlflow.get_run(run.info.run_id).info.status != "FINISHED":
        raise RuntimeError("Final training run incomplete")
    logging.info("Verified serialized estimator and policy: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


logging.basicConfig(filename=snakemake.log[0], filemode="w", level=logging.INFO)
with threadpool_limits(limits=1):
    main(snakemake)
