"""Generate one nested-CV probability per development structure."""

import hashlib
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"

import mlflow
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, matthews_corrcoef, roc_auc_score)
from threadpoolctl import threadpool_limits

root = Path(snakemake.scriptdir)
sys.path[:0] = [str(root), str(root.parent / "acquisition")]
from nested_models import fit_outer
from paired_brier import read_development, scaffold_components
from phase2_io import rule_log, write_json


def sha(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_inputs(sm, rep):
    frozen = sm.params.frozen
    for name in ("development", "index"):
        if sha(sm.input[name]) != frozen[name]:
            raise ValueError(f"Unexpected {name} digest")
    matrices = {}
    for name, path in zip(sm.params.matrix_names, sm.input.matrices, strict=True):
        if sha(path) != frozen["matrices"][name]:
            raise ValueError(f"Unexpected {name} matrix digest")
        matrices[name] = np.load(path, mmap_mode="r", allow_pickle=False)
    if set(matrices) != set(frozen["matrices"]):
        raise ValueError("All frozen matrices are required to reconstruct the split groups")
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False,
                        usecols=["structure_id", "row_index", "related_form_group_id", "scaffold_id"])
    groups = scaffold_components(dev, index, matrices.values())
    if dev.groupby(groups).scaffold_fold.nunique().max() != 1:
        raise ValueError("A component crosses frozen validation folds")
    receipt = json.loads(Path(sm.input.feature_receipt).read_text())
    source = mlflow.get_run(receipt["run_id"])
    if (not receipt["ok"] or receipt["representation"] != rep
            or source.info.status != "FINISHED" or source.info.lifecycle_stage != "active"
            or source.data.tags["feature.matrix_sha256"] != frozen["matrices"][rep]
            or source.data.tags["feature.index_sha256"] != frozen["index"]):
        raise ValueError("Feature tracking provenance mismatch")
    return dev, matrices[rep][dev.row_index.to_numpy()], groups, source.info.run_id


def scores(y, p, threshold):
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Missing or invalid probabilities")
    predicted = p >= threshold
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return dict(n=len(y), brier_score=brier_score_loss(y, p), roc_auc=roc_auc_score(y, p),
                average_precision=average_precision_score(y, p), mcc=matthews_corrcoef(y, predicted),
                f1=f1_score(y, predicted), sensitivity=tp/(tp+fn), specificity=tn/(tn+fp),
                tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))


def run(sm):
    cfg = sm.params.settings
    model, rep = sm.wildcards.model, sm.wildcards.representation
    if model not in cfg["models"] or rep not in cfg["representations"]:
        raise ValueError("Unregistered candidate")
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    dev, X, groups, source = load_inputs(sm, rep)
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    oof = np.full(len(y), np.nan)
    threshold = sm.params.threshold
    tags = {"source.feature_run_id": source, "scope": "strict_development",
            "git.commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "git.dirty": str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower(),
            "development_sha256": sha(sm.input.development)}
    tags.update({f"sha256.{Path(p).name}": sha(p) for p in sm.input.provenance})
    mlflow.set_experiment(sm.params.experiment)
    rows, children = [], {}
    with mlflow.start_run(run_name=f"nested-{rep}-{model}", tags=tags) as parent:
        mlflow.log_params(dict(model=model, representation=rep, threshold=threshold,
                               seed=cfg["seed"], outer_folds=len(np.unique(folds)),
                               sklearn=sklearn.__version__, xgboost=xgboost.__version__))
        mlflow.log_dict(dict(cfg), "search_space.json")
        for fold in np.unique(folds):
            test = folds == fold
            seed = int(cfg["seed"]) + int(fold)
            with mlflow.start_run(run_name=f"outer-{fold}", nested=True) as child:
                children[str(fold)] = child.info.run_id
                fitted, details = fit_outer(X[~test], y[~test], groups[~test],
                                            model, rep, cfg, seed)
                if list(fitted.classes_) != [0, 1]:
                    raise ValueError("Unexpected estimator class order")
                oof[test] = fitted.predict_proba(X[test])[:, 1]
                metrics = scores(y[test], oof[test], threshold)
                mlflow.log_params(dict(outer_fold=int(fold), seed=seed,
                                       calibration=details["calibration"],
                                       **details["selected_params"]))
                mlflow.log_metric("inner_brier", details["inner_brier"])
                mlflow.log_dict(details, "inner_search.json")
                mlflow.log_metrics(metrics)
                rows.append(dict(scope="fold", fold=str(fold), run_id=child.info.run_id, **metrics))
                logging.info("Outer fold %d: %s", fold, metrics)
        pooled = scores(y, oof, threshold)
        mlflow.log_metrics(pooled)
        rows.append(dict(scope="pooled", fold="", run_id=parent.info.run_id, **pooled))
        results = pd.DataFrame(rows).assign(model=model, representation=rep)
        results.to_csv(sm.output.metrics, sep="\t", index=False)
        predictions = dev[["scaffold_fold", "y"]].rename(columns={"scaffold_fold": "fold"})
        predictions.assign(probability=oof).to_csv(sm.output.predictions, sep="\t")
        mlflow.set_tag("oof_sha256", sha(sm.output.predictions))
        mlflow.log_artifact(sm.output.metrics)
    for fold, run_id in children.items():
        child = mlflow.get_run(run_id)
        if child.info.status != "FINISHED" or child.data.tags["mlflow.parentRunId"] != parent.info.run_id:
            raise RuntimeError(f"Missing nested run {fold}")
    if mlflow.get_run(parent.info.run_id).info.status != "FINISHED":
        raise RuntimeError("Incomplete parent run")
    write_json(sm.output.receipt, dict(parent_run_id=parent.info.run_id, fold_run_ids=children,
                                      oof_sha256=sha(sm.output.predictions)))


with rule_log(snakemake.log[0]), threadpool_limits(limits=1):
    run(snakemake)
