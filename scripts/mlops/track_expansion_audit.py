"""Publish only aggregate structural eligibility and lineage digests."""

import hashlib
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


sm = snakemake
logging.basicConfig(filename=sm.log[0], filemode="w", level=logging.INFO)
mlflow.set_tracking_uri(sm.params.tracking_uri)
mlflow.set_experiment(sm.params.experiment)
tags = {f"sha256.{name}": digest(path) for name, path in sm.input.items()}
with mlflow.start_run(run_name="matched-expansion-eligibility", tags=tags) as run:
    mlflow.log_artifact(sm.input.qc)
    run_id = run.info.run_id
stored = mlflow.get_run(run_id)
if stored.info.status != "FINISHED" or any(stored.data.tags.get(k) != v for k, v in tags.items()):
    raise RuntimeError("MLflow did not preserve the eligibility digests")
with TemporaryDirectory() as tmp:
    copy = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=Path(sm.input.qc).name,
                                               dst_path=tmp)
    if digest(copy) != tags["sha256.qc"]:
        raise RuntimeError("MLflow audit table differs from local output")
logging.info("Verified eligibility run %s", run_id)
Path(sm.output.receipt).write_text(run_id + "\n")
