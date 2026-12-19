"""Link the aggregate bootstrap table to the development comparison."""

import hashlib
import logging
from pathlib import Path

import mlflow


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


sm = snakemake
logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
mlflow.set_tracking_uri(sm.params.tracking_uri)
experiment = mlflow.get_experiment_by_name(sm.params.experiment)
parent_id = Path(sm.input.comparison).read_text().strip()
source = mlflow.get_run(parent_id)
if (source.info.status != "FINISHED" or source.info.experiment_id != experiment.experiment_id
        or source.data.params["development_sha256"] != digest(sm.input.development)):
    raise ValueError("Source comparison does not match the development manifest")
tags = {"source.comparison_run_id": parent_id, "scope": "development_only",
        "script_sha256": digest(sm.input.script_path), "table_sha256": digest(sm.input.table)}
for candidate, path in zip(sm.params.candidates, sm.input.predictions, strict=True):
    tags[f"oof_sha256.{candidate}"] = digest(path)
with mlflow.start_run(experiment_id=experiment.experiment_id,
                      run_name="paired-brier-bootstrap", tags=tags) as run:
    mlflow.log_params(dict(sm.params.settings))
    mlflow.log_artifact(sm.input.table)
    run_id = run.info.run_id
if mlflow.get_run(run_id).info.status != "FINISHED":
    raise RuntimeError("Tracking did not finish")
logging.info("Bootstrap run %s; source comparison %s", run_id, parent_id)
Path(sm.output.receipt).write_text(run_id + "\n")
