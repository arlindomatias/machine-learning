"""Run one matched training-expansion procedure on the frozen scaffold folds."""

import csv
import hashlib
import json
import logging
import os
import subprocess
import sys
import warnings
from pathlib import Path

if __name__ == "__main__":
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[variable] = "1"
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    scripts = Path(snakemake.scriptdir)
    sys.path[:0] = [str(scripts), str(scripts.parent / "acquisition")]

import mlflow
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             f1_score, matthews_corrcoef, roc_auc_score)
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from nested_models import fit_outer
from paired_brier import read_development, scaffold_components
from phase2_io import rule_log, write_json, write_tsv


REPRESENTATIONS = {"FS01", "FS04", "FS05", "FS07"}
FOLDS = range(5)
LABELS = {"BBB-": 0, "BBB+": 1}
INDEX_TYPES = {"structure_id": str, "row_index": int, "related_form_group_id": str, "scaffold_id": str}
ELIGIBILITY_TYPES = {"structure_id": str, "row_index": int, "fold": int, "eligible": int,
                     "component_id": str, "reason": str}
METRIC_FIELDS = ("scope", "fold", "run_id", "n", "brier_score", "roc_auc", "average_precision", "mcc",
                 "f1", "sensitivity", "specificity", "tn", "fp", "fn", "tp", "model", "representation")
PREDICTION_FIELDS = ("structure_id", "fold", "y", "probability")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frozen_inputs(sm):
    frozen = sm.params.frozen
    names = list(sm.params.matrix_names)
    matrices = dict(zip(names, sm.input.matrices, strict=True))
    if len(names) != 4 or set(names) != REPRESENTATIONS or set(frozen["matrices"]) != REPRESENTATIONS:
        raise ValueError("All four frozen feature matrices are required")
    paths = {"development": sm.input.development, "index": sm.input.index, "labels": sm.input.labels,
             **matrices}
    expected = {"development": frozen["development"], "index": frozen["index"],
                "labels": sm.params.expansion["labels"], **frozen["matrices"]}
    digests = {}
    for name, path in paths.items():
        digests[name] = sha256(path)
        if digests[name] != expected[name]:
            raise ValueError(f"Frozen input SHA-256 mismatch: {name}")
    return matrices, digests


def verify_sources(inputs, representation, digests):
    audit_id = Path(inputs.audit_receipt).read_text(encoding="utf-8").strip()
    audit = mlflow.get_run(audit_id)
    if (audit.info.status != "FINISHED" or audit.info.lifecycle_stage != "active"
            or audit.data.tags.get("sha256.eligibility") != digests["eligibility"]):
        raise ValueError("Eligibility TSV does not match an active, finished expansion audit")

    receipt = json.loads(Path(inputs.feature_receipt).read_text(encoding="utf-8"))
    feature = mlflow.get_run(receipt["run_id"])
    if (receipt.get("ok") is not True or receipt.get("representation") != representation
            or feature.info.status != "FINISHED" or feature.info.lifecycle_stage != "active"
            or feature.data.tags.get("feature.matrix_sha256") != digests[representation]
            or feature.data.tags.get("feature.index_sha256") != digests["index"]):
        raise ValueError("Feature receipt or frozen matrix/index digests do not match")
    return {"source.feature_run_id": feature.info.run_id, "source.expansion_audit_run_id": audit.info.run_id}


def load_eligibility(source, development, index):
    audit = pd.read_csv(source, sep="\t", dtype=ELIGIBILITY_TYPES, keep_default_na=False)
    if set(audit.columns) != ELIGIBILITY_TYPES.keys():
        raise ValueError("Unexpected expansion eligibility schema")
    if (not set(audit["fold"]) <= set(FOLDS) or audit.duplicated(["structure_id", "fold"]).any()
            or (audit["structure_id"].str.strip() == "").any()
            or audit["structure_id"].isin(development.index).any()
            or not audit["reason"].isin({"eligible", "holdout", "validation", "both"}).all()
            or not np.array_equal(audit["eligible"], audit["reason"].eq("eligible").astype(int))
            or not audit.groupby("structure_id").size().eq(len(FOLDS)).all()):
        raise ValueError("Malformed eligibility flags, fold assignments or expansion IDs")
    offsets = index.set_index("structure_id", verify_integrity=True)["row_index"]
    if (not audit["structure_id"].isin(offsets.index).all()
            or not np.array_equal(offsets.loc[audit["structure_id"]], audit["row_index"])):
        raise ValueError("Audit structure IDs and feature offsets do not match")
    return audit.loc[audit["eligible"] == 1, ["structure_id", "row_index", "fold"]]


def load_expanded_labels(source, eligible_ids):
    """Read only labels for structures admitted to at least one outer train."""
    selected = {}
    with Path(source).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or not {"view", "structure_id", "published_class"} <= set(header):
            raise ValueError("Unexpected label table schema")
        for row in reader:
            structure_id = row["structure_id"]
            if structure_id not in eligible_ids:
                continue
            view = row["view"]
            if view in {"strict_primary", "matched_transfer"}:
                raise ValueError("An eligible addition also belongs to the strict or transfer cohort")
            if view == "expanded_primary":
                if structure_id in selected or row["published_class"] not in LABELS:
                    raise ValueError("Missing, invalid or duplicate expanded training label")
                selected[structure_id] = LABELS[row["published_class"]]
    if selected.keys() != eligible_ids:
        raise ValueError("Expanded-only labels do not cover eligible training additions")
    return selected


def training_folds(development, index, matrices, eligibility, labels):
    plans = []
    for fold in FOLDS:
        validation = development["scaffold_fold"].eq(fold).to_numpy()
        strict = development.loc[~validation, ["row_index", "y"]]
        additional = (eligibility.loc[eligibility["fold"] == fold, ["structure_id", "row_index"]]
                      .set_index("structure_id"))
        additional["y"] = additional.index.map(labels).astype(int)
        training = pd.concat([strict, additional]).sort_values("row_index")
        if set(strict["y"]) != {0, 1} or set(development.loc[validation, "y"]) != {0, 1}:
            raise ValueError(f"Both classes are required in the frozen strict partitions of fold {fold}")
        # Rebuild the union on admitted training rows only. The audit's full
        # component IDs can include bridges through rows blocked in this fold.
        groups = scaffold_components(training, index, matrices.values())
        plans.append((validation, training, groups, len(additional)))
    return plans


def logistic_probability(train_x, train_y, validation_x, settings):
    """Apply the fixed phase 4 logistic model and descriptor preprocessing."""
    layout = settings["representations"]["FS07"]
    logistic = settings["logistic"]
    if logistic["C"] != 1 or train_x.shape[1] != layout["columns"]:
        raise ValueError("Matched logistic requires phase 4 FS07 with C=1")
    train_x = train_x.astype(np.float64, copy=True)
    validation_x = validation_x.astype(np.float64, copy=True)
    continuous = layout["continuous_columns"]
    scaler = StandardScaler()
    train_x[:, continuous] = scaler.fit_transform(train_x[:, continuous])
    validation_x[:, continuous] = scaler.transform(validation_x[:, continuous])
    estimator = LogisticRegression(
        alpha=1 / logistic["C"], l1_ratio=0.0, class_weight=None, solver=logistic["solver"],
        tol=logistic["tolerance"], max_iter=logistic["max_iterations"],
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        estimator.fit(train_x, train_y)
    if np.any(estimator.n_iter_ >= logistic["max_iterations"]):
        raise RuntimeError("Logistic regression reached the configured iteration limit")
    return positive_probability(estimator, validation_x)


def positive_probability(estimator, X):
    if list(estimator.classes_) != [0, 1]:
        raise ValueError("Unexpected estimator class order")
    return estimator.predict_proba(X)[:, 1]


def scores(y, p, threshold):
    """Match the fixed outer-validation summary in evaluate_nested.py."""
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Missing or invalid probabilities")
    prediction = p >= threshold
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(y, prediction, labels=[0, 1]).ravel())
    return dict(n=len(y), brier_score=brier_score_loss(y, p), roc_auc=roc_auc_score(y, p),
                average_precision=average_precision_score(y, p), mcc=matthews_corrcoef(y, prediction),
                f1=f1_score(y, prediction), sensitivity=tp / (tp + fn), specificity=tn / (tn + fp),
                tn=tn, fp=fp, fn=fn, tp=tp)


def run(sm):
    model, representation = sm.wildcards.model, sm.wildcards.representation
    if sm.params.expansion["candidates"].get(model) != representation:
        raise ValueError("Unregistered matched expansion candidate")
    baseline = sm.params.baselines
    nested = sm.params.nested
    threshold = baseline["threshold"]
    matrix_paths, digests = frozen_inputs(sm)
    for name in ("eligibility", "audit_receipt", "feature_receipt"):
        digests[name] = sha256(getattr(sm.input, name))
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    sources = verify_sources(sm.input, representation, digests)
    development = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", usecols=INDEX_TYPES.keys(), dtype=INDEX_TYPES,
                        keep_default_na=False)
    # Validate validation-row offsets separately from reconstructing training groups.
    offsets = index.set_index("structure_id", verify_integrity=True)["row_index"]
    if (not development.index.isin(offsets.index).all()
            or not np.array_equal(offsets.loc[development.index], development["row_index"])):
        raise ValueError("Frozen development offsets differ from the feature index")
    eligible = load_eligibility(sm.input.eligibility, development, index)
    expanded_labels = load_expanded_labels(sm.input.labels, set(eligible["structure_id"]))
    matrices = {name: np.load(path, mmap_mode="r", allow_pickle=False) for name, path in matrix_paths.items()}
    plans = training_folds(development, index, matrices, eligible, expanded_labels)

    tags = {
        **sources, "scope": "strict_development", "training_cohort": "strict_plus_eligible_expanded",
        "git.commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "git.dirty": str(bool(subprocess.check_output(["git", "status", "--porcelain"]))).lower(),
        "development_sha256": digests["development"],
    }
    tags.update({f"sha256.{name}": digest for name, digest in digests.items()})
    for path in sm.input.provenance:
        key = f"sha256.{Path(path).name}"
        digest = sha256(path)
        if key in tags and tags[key] != digest:
            raise ValueError(f"Ambiguous provenance basename: {Path(path).name}")
        tags[key] = digest

    mlflow.set_experiment(sm.params.experiment)
    X = matrices[representation]
    y = development["y"].to_numpy()
    folds = development["scaffold_fold"].to_numpy()
    oof = np.full(len(y), np.nan)
    rows, children = [], {}
    with mlflow.start_run(run_name=f"expansion-{representation}-{model}", tags=tags) as parent:
        mlflow.log_params(dict(model=model, representation=representation, threshold=threshold,
                               outer_folds=len(FOLDS), sklearn=sklearn.__version__,
                               xgboost=xgboost.__version__, numpy=np.__version__))
        if model == "logistic":
            mlflow.log_dict(dict(baseline), "baseline_settings.json")
        else:
            mlflow.log_param("seed", nested["seed"])
            mlflow.log_dict(dict(nested), "search_space.json")
        for fold, (validation, training, groups, n_added) in enumerate(plans):
            train_x = X[training["row_index"].to_numpy()]
            train_y = training["y"].to_numpy()
            validation_x = X[development.loc[validation, "row_index"].to_numpy()]
            seed = int(nested["seed"]) + fold
            with mlflow.start_run(run_name=f"outer-{fold}", nested=True) as child:
                children[str(fold)] = child.info.run_id
                mlflow.log_params(dict(outer_fold=fold, strict_training_rows=len(training) - n_added,
                                       added_training_rows=n_added, training_rows=len(training),
                                       training_groups=len(np.unique(groups))))
                if model == "logistic":
                    oof[validation] = logistic_probability(train_x, train_y, validation_x, baseline)
                    mlflow.log_params(dict(C=1.0, calibration="uncalibrated"))
                else:
                    fitted, details = fit_outer(train_x, train_y, groups, model, representation, nested, seed)
                    oof[validation] = positive_probability(fitted, validation_x)
                    mlflow.log_params(dict(seed=seed, calibration=details["calibration"],
                                           **details["selected_params"]))
                    mlflow.log_metric("inner_brier", details["inner_brier"])
                    mlflow.log_dict(details, "inner_search.json")
                metrics = scores(y[validation], oof[validation], threshold)
                mlflow.log_metrics(metrics)
                rows.append(dict(scope="fold", fold=str(fold), run_id=child.info.run_id,
                                 model=model, representation=representation, **metrics))
                logging.info("Outer fold %d: %d eligible additions; %s", fold, n_added, metrics)
        pooled = scores(y, oof, threshold)
        mlflow.log_metrics(pooled)
        rows.append(dict(scope="pooled", fold="", run_id=parent.info.run_id,
                         model=model, representation=representation, **pooled))
        write_tsv(sm.output.metrics, METRIC_FIELDS, rows)
        write_tsv(sm.output.predictions, PREDICTION_FIELDS, (
            dict(structure_id=structure_id, fold=int(fold), y=int(label), probability=float(probability))
            for structure_id, fold, label, probability in zip(development.index, folds, y, oof, strict=True)
        ))
        oof_digest = sha256(sm.output.predictions)
        mlflow.set_tag("oof_sha256", oof_digest)
        mlflow.log_artifact(sm.output.metrics)

    for fold, run_id in children.items():
        child = mlflow.get_run(run_id)
        if (child.info.status != "FINISHED" or child.info.lifecycle_stage != "active"
                or child.data.tags.get("mlflow.parentRunId") != parent.info.run_id):
            raise RuntimeError(f"Missing or incomplete nested run for outer fold {fold}")
    stored = mlflow.get_run(parent.info.run_id)
    if (stored.info.status != "FINISHED" or stored.info.lifecycle_stage != "active"
            or stored.data.tags.get("oof_sha256") != oof_digest):
        raise RuntimeError("Incomplete matched expansion parent run")
    write_json(sm.output.receipt, dict(parent_run_id=parent.info.run_id, fold_run_ids=children,
                                      oof_sha256=oof_digest))


if __name__ == "__main__":
    with rule_log(snakemake.log[0]), threadpool_limits(limits=1):
        run(snakemake)
