"""Compare matched strict and expanded training procedures on fixed validation rows."""

import json
import sys
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

root = Path(snakemake.scriptdir)
sys.path[:0] = [str(root), str(root.parent / "acquisition")]
from calibration_metrics import diagnose
from paired_brier import bootstrap_differences, read_development, read_probabilities, scaffold_components
from phase2_io import rule_log
from verify_nested import provenance_tags, verify_metrics


def load_pair(path, run_id, model, rep, dev, expected=None):
    run = mlflow.get_run(run_id)
    if (run.info.status != "FINISHED" or run.info.lifecycle_stage != "active"
            or run.data.params["model"] != model or run.data.params["representation"] != rep):
        raise ValueError(f"Invalid source run: {run_id}")
    checksum = next(iter(provenance_tags([path]).values()))
    if checksum != (expected or run.data.tags["oof_sha256"]):
        raise ValueError(f"Frozen prediction mismatch: {path}")
    parsed = read_probabilities(path, dev)
    frame = pd.read_csv(path, sep="\t", converters={"probability": float}, index_col="structure_id")
    p = frame.loc[dev.index, "probability"].to_numpy()
    if not np.allclose(parsed, p, atol=1e-15, rtol=0):
        raise ValueError("Inconsistent prediction parsing")
    if not np.isclose(np.mean((dev.y.to_numpy()-p)**2), run.data.metrics["brier_score"],
                      rtol=0, atol=1e-12):
        raise ValueError(f"Source Brier score mismatch: {run_id}")
    return run, p


def main(sm):
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    frozen = sm.params.frozen
    files = {"development": sm.input.development, "index": sm.input.index,
             **dict(zip(sm.params.matrix_names, sm.input.matrices, strict=True))}
    for name, path in files.items():
        expected = frozen["matrices"].get(name) or frozen[name]
        if next(iter(provenance_tags([path]).values())) != expected:
            raise ValueError(f"Changed input: {name}")
    dev = read_development(sm.input.development)
    index = pd.read_csv(sm.input.index, sep="\t", keep_default_na=False)
    groups = scaffold_components(dev, index, (np.load(p, mmap_mode="r") for p in sm.input.matrices))
    y, folds = dev.y.to_numpy(), dev.scaffold_fold.to_numpy()
    baseline = pd.read_csv(sm.input.baseline, sep="\t")
    baseline = baseline[baseline.design == "scaffold"].rename(columns={"parent_run_id": "run_id"})
    nested = pd.read_csv(sm.input.nested, sep="\t")
    strict = pd.concat([baseline, nested]).set_index(["model", "representation"], verify_integrity=True)
    rows, changes, metrics = [], [], []
    cal = sm.params.calibration
    for (model, rep), before, after, table, receipt in zip(
            sm.params.grid, sm.input.strict, sm.input.expanded, sm.input.metrics,
            sm.input.receipts, strict=True):
        original = strict.loc[(model, rep)].run_id
        _, p0 = load_pair(before, original, model, rep, dev,
                          frozen["predictions"].get(f"{model}_{rep}"))
        info = json.loads(Path(receipt).read_text())
        run, p1 = load_pair(after, info["parent_run_id"], model, rep, dev)
        frame = pd.read_csv(table, sep="\t", dtype={"fold": str}, keep_default_na=False)
        if not frame.model.eq(model).all() or not frame.representation.eq(rep).all():
            raise ValueError("Misassigned expansion metric table")
        verify_metrics(run, info, frame, y, p1, folds, sm.params.threshold)
        metrics.append(frame)
        delta = (y-p1)**2 - (y-p0)**2
        changes.append(delta)
        row = dict(model=model, representation=rep, strict_run=original,
                   expanded_run=run.info.run_id,
                   improved_folds=sum(delta[folds == f].mean() < 0 for f in np.unique(folds)))
        for label, p in (("strict", p0), ("expanded", p1)):
            diagnostics, _ = diagnose(y, p, cal["n_bins"], cal["epsilon"])
            for key in ("brier_score", "log_loss", "ece", "n_wrong_extremes"):
                row[f"{label}_{key}"] = diagnostics[key]
            row[f"{label}_specificity"] = (p[y == 0] < sm.params.threshold).mean()
            row[f"{label}_sensitivity"] = (p[y == 1] >= sm.params.threshold).mean()
        rows.append(row)
    cfg = sm.params.bootstrap
    point, (low, high) = bootstrap_differences(np.column_stack(changes), groups, folds,
                                              cfg["seed"], cfg["replicates"], cfg["confidence"])
    summary = pd.DataFrame(rows).assign(delta_brier=point, ci_lower=low, ci_upper=high)
    summary.to_csv(sm.output.table, sep="\t", index=False)
    pd.concat(metrics).to_csv(sm.output.metrics, sep="\t", index=False)
    mlflow.set_experiment(sm.params.experiment)
    with mlflow.start_run(run_name="matched-expansion-comparison") as run:
        mlflow.log_params({k: cfg[k] for k in ("seed", "replicates", "confidence")})
        mlflow.log_params(dict(n_development=len(y), n_groups=len(set(groups)),
                               threshold=sm.params.threshold, ece_bins=cal["n_bins"],
                               epsilon=cal["epsilon"], contrast="expanded_minus_strict"))
        mlflow.set_tag("source.audit_run_id", Path(sm.input.audit_receipt).read_text().strip())
        mlflow.set_tag("development_sha256", frozen["development"])
        mlflow.log_artifact(sm.output.table)
        mlflow.log_artifact(sm.output.metrics)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


with rule_log(snakemake.log[0]):
    main(snakemake)
