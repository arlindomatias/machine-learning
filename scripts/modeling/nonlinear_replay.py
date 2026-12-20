"""Replay fixed outer-fold estimators and explain their validation predictions."""

import hashlib
import json
import logging
import sys
import warnings
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from sklearn import config_context
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(snakemake.scriptdir)))
from nested_models import _GroupedClassifier, _pipeline
from nonlinear_metrics import svm_importance, tree_shap
from paired_brier import read_development, read_probabilities, scaffold_components
from verify_nested import provenance_tags, verify_search


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_data(sm):
    frozen = sm.params.frozen
    for key in ("development", "index"):
        if digest(sm.input[key]) != frozen[key]:
            raise ValueError(f"Changed {key}")
    matrices = {}
    for rep, path in zip(sm.params.matrix_names, sm.input.matrices, strict=True):
        if digest(path) != frozen["matrices"][rep]:
            raise ValueError(f"Changed {rep}")
        matrices[rep] = np.load(path, mmap_mode="r")
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False,
                        usecols=["structure_id", "row_index", "related_form_group_id", "scaffold_id"])
    groups = scaffold_components(dev, index, matrices.values())
    if dev.groupby(groups).scaffold_fold.nunique().max() != 1:
        raise ValueError("Overlapping validation components")
    return dev, groups, matrices


def recover(child_id, parent, model, rep, fold, cfg):
    child = mlflow.get_run(child_id)
    seed = int(cfg["seed"]) + fold
    if (child.info.status != "FINISHED" or child.info.lifecycle_stage != "active"
            or child.info.experiment_id != parent.info.experiment_id
            or child.data.tags["mlflow.parentRunId"] != parent.info.run_id
            or int(child.data.params["outer_fold"]) != fold or int(child.data.params["seed"]) != seed):
        raise ValueError(f"Invalid source fold {child_id}")
    record = mlflow.artifacts.load_dict(f"runs:/{child_id}/inner_search.json")
    params, method = record["selected_params"], record["calibration"]
    grid = cfg["search_space"][model]
    if (record["seed"] != seed or method != child.data.params["calibration"]
            or set(params) != set(grid) or any(v not in grid[k] or str(v) != child.data.params[k]
                                               for k, v in params.items())):
        raise ValueError(f"Selected settings differ from original run: {child_id}")
    continuous = cfg["layouts"][rep]["continuous_columns"]
    if continuous:
        raise ValueError("Attribution requires raw binary inputs")
    pipeline = _pipeline(model, continuous, cfg, seed)
    pipeline.set_params(**{f"model__{k}": v for k, v in params.items()})
    return _GroupedClassifier(pipeline, method, cfg["calibration_folds"], seed)


def main(sm):
    cfg = sm.params.settings
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    experiment = mlflow.get_experiment_by_name(sm.params.experiment)
    dev, groups, matrices = load_data(sm)
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    if digest(sm.input.calibration) != sm.params.calibration_hash:
        raise ValueError("Changed calibration table")
    sources = pd.read_csv(sm.input.calibration, sep="\t").set_index(
        ["model", "representation"], verify_integrity=True)
    trees, replay = [], []
    for (model, rep), path, log in zip(sm.params.grid, sm.input.predictions, sm.input.receipts, strict=True):
        ref = sources.loc[model, rep]
        receipt = json.loads(Path(log).read_text())
        parent = mlflow.get_run(ref.source_run_id)
        verify_search(parent, receipt, provenance_tags(sm.input.provenance), .5, experiment.experiment_id)
        if (parent.info.status != "FINISHED" or parent.info.run_id != receipt["parent_run_id"]
                or parent.data.params["model"] != model or parent.data.params["representation"] != rep
                or digest(path) != ref.oof_sha256 or ref.oof_sha256 != receipt["oof_sha256"]):
            raise ValueError(f"Invalid source: {model}/{rep}")
        p = read_probabilities(path, dev)
        x = matrices[rep][dev.row_index.to_numpy()]
        per_fold = []
        for fold in range(len(np.unique(folds))):
            mask = folds == fold
            child = receipt["fold_run_ids"][str(fold)]
            fitted = recover(child, parent, model, rep, fold, sm.params.nested)
            fitted.fit(x[~mask], y[~mask], calibration_groups=groups[~mask])
            predicted = fitted.predict_proba(x[mask])[:, 1]
            error = np.max(np.abs(predicted - p[mask]))
            if not np.isfinite(error) or error > cfg["tolerance"]:
                raise ValueError(f"Replay failed for {model} fold {fold}: {error}")
            residual = None
            if model == "svm":
                values = svm_importance(fitted, x[mask], y[mask], cfg["repeats"],
                                        cfg["permutation_seed"] + fold)
            else:
                shap_values, residual = tree_shap(fitted, x[mask])
                values = np.abs(shap_values).mean(axis=0)
            if not np.isfinite(values).all():
                raise ValueError("Non-finite importance")
            per_fold.append(values)
            replay.append(dict(model=model, representation=rep, fold=fold, n=mask.sum(),
                               calibration=fitted.calibration, max_probability_error=error,
                               max_tree_additivity_error=residual, source_run=parent.info.run_id,
                               source_fold=child, oof_sha256=ref.oof_sha256))
            logging.info("%s fold %d verified, max error %.3g", model, fold, error)
        pooled = np.average(per_fold, axis=0, weights=np.bincount(folds))
        result = pd.DataFrame({"bit": np.arange(x.shape[1])})
        if model == "svm":
            result["mean_delta_brier"] = pooled.mean(axis=0)
            result["permutation_sd"] = pooled.std(axis=0, ddof=1)
            for fold, values in enumerate(per_fold):
                result[f"fold_{fold}"] = values.mean(axis=0)
            result.to_csv(sm.output.svm, sep="\t", index=False)
        else:
            result["model"] = model
            result["mean_abs_shap"] = pooled
            for fold, values in enumerate(per_fold):
                result[f"fold_{fold}"] = values
            trees.append(result)
    pd.concat(trees).to_csv(sm.output.trees, sep="\t", index=False)
    pd.DataFrame(replay).to_csv(sm.output.replay, sep="\t", index=False)


logging.basicConfig(filename=snakemake.log[0], filemode="w", level=logging.INFO)
with threadpool_limits(limits=1), config_context(enable_metadata_routing=False), warnings.catch_warnings():
    warnings.simplefilter("error", ConvergenceWarning)
    main(snakemake)
