"""Relate logistic bit importance to folding ambiguity on development structures."""

import hashlib
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_artifact(run_id, path):
    with TemporaryDirectory() as tmp:
        copy = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=Path(path).name,
                                                   dst_path=tmp)
        if digest(copy) != digest(path):
            raise ValueError(f"Artifact mismatch: {path}")


# <figure name="morgan_collisions">
def plot_bits(top, env, path):
    """`env` names what each bit stands for.

    The rows used to be bare feature indices, so the figure asked the reader to accept that
    bit 0807 matters without saying what it is. A folded bit has no single meaning, so the
    label carries the most common of the substructures folded into it, as a SMARTS fragment.
    """
    common = (env.sort_values(["n_structures", "identifier"], ascending=[False, True])
                 .drop_duplicates("bit").set_index("bit"))
    labels = [f"{feature}\n{common.example_fragment[bit]} (r={common.example_radius[bit]})"
              for bit, feature in zip(top.index, top.feature)]
    fig, axes = plt.subplots(1, 3, figsize=(12, 6), sharey=True)
    y = np.arange(len(top))
    for ax, key, title, color in zip(
        axes, ["mean_abs_shap", "n_structures", "n_identifiers"],
        ["Mean |SHAP| (log odds)", "Structures with bit on", "Distinct sparse identifiers"],
        ["#116c87", "#567499", "#b45932"], strict=True
    ):
        bars = ax.barh(y, top[key], height=.65, color=color)
        ax.bar_label(bars, fmt="%.3f" if key == "mean_abs_shap" else "%.0f", padding=4)
        ax.set_title(title, loc="left", pad=12)
        ax.set_xlim(0, top[key].max() * 1.3)
        ax.set_xticks([])
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    axes[0].set_yticks(y, labels, fontsize=8)
    axes[0].invert_yaxis()
    fig.suptitle("Logistic FS07  /  Morgan bits in strict development", weight="bold", fontsize=15)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
# </figure>


def main(sm):
    logging.basicConfig(filename=sm.log[0], filemode="w", level=logging.INFO)
    cfg = sm.params.settings
    mlflow.set_tracking_uri(sm.params.tracking_uri)
    exp = mlflow.get_experiment_by_name(sm.params.experiment)
    source = mlflow.get_run(cfg["source_run"])
    tags = {f"sha256.{name}": digest(path) for name, path in sm.input.items()}
    if (source.info.experiment_id != exp.experiment_id or source.info.status != "FINISHED"
            or source.info.lifecycle_stage != "active" or tags["sha256.shap"] != cfg["shap_sha256"]
            or source.data.tags["sha256.features"] != tags["sha256.features"]):
        raise ValueError("Invalid linear attribution source")
    verify_artifact(source.info.run_id, sm.input.shap)
    tags["source.interpretation"] = source.info.run_id
    for key in ("development", "index"):
        tags[f"sha256.{key}"] = sm.params.frozen[key]
    for rep in ("FS05", "FS07"):
        tags[f"sha256.{rep}"] = sm.params.frozen["matrices"][rep]
    bits = pd.read_csv(sm.input.bits, sep="\t").set_index("bit", verify_integrity=True)
    env = pd.read_csv(sm.input.environments, sep="\t", keep_default_na=False)
    size = sm.params.morgan["n_bits"]
    top = bits.sort_values(["mean_abs_shap", "bit"], ascending=[False, True]).head(cfg["top_bits"])
    if (set(bits.index) != set(range(size)) or set(env.bit) != set(top.index)
            or not (env.identifier % size == env.bit).all()
            or not env.groupby("bit").identifier.nunique().reindex(top.index).eq(top.n_identifiers).all()):
        raise ValueError("Environment table does not match bit summary")
    plot_bits(top, env, sm.output.plot)
    with mlflow.start_run(run_name="development-morgan-collisions", experiment_id=exp.experiment_id,
                          tags=tags) as run:
        mlflow.log_params({**sm.params.morgan, "top_bits": cfg["top_bits"]})
        mlflow.log_metrics(dict(active_bits=int((bits.n_structures > 0).sum()),
                                shared_bits=int((bits.n_identifiers > 1).sum()),
                                shared_top_bits=int((top.n_identifiers > 1).sum())))
        for path in (sm.input.bits, sm.input.environments, sm.output.plot):
            mlflow.log_artifact(path)
            verify_artifact(run.info.run_id, path)
    logging.info("Verified mapping artifacts: %s", run.info.run_id)
    Path(sm.output.receipt).write_text(run.info.run_id + "\n")


main(snakemake)
