"""Score the frozen models of one stage on the held-out test partition."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from expression_classification.evaluation import (  # noqa: E402
    evaluate_model,
    paired_stratified_bootstrap,
)
from expression_classification.predict import STAGE_MODELS, stage_probabilities  # noqa: E402
from expression_classification.project import (  # noqa: E402
    file_sha256,
    load_config,
    load_expression,
    load_preprocessor,
    partition,
    preprocessing_path,
    project_directory,
    read_manifest,
    write_json,
)


def _model_file(project: Path, stage: str, name: str) -> Path:
    directory = project / "artifacts" / stage / name
    if stage == "reduction":
        return directory / "classifier" / "model.joblib"
    return directory / ("model.keras" if name == "mlp" else "model.joblib")


def _reducer_files(project: Path, stage: str, name: str) -> dict[str, Path]:
    """Every file of a reduction stage whose digest the validation record pinned."""
    if stage != "reduction":
        return {}
    directory = project / "artifacts" / stage / name
    reducer = directory / "reducer"
    if reducer.is_dir():
        return {path.name: path for path in sorted(reducer.iterdir()) if path.is_file()}
    return {"reducer.joblib": directory / "reducer.joblib"}


def _verify_frozen_inputs(project: Path, config: dict) -> dict[str, str]:
    """Hash the manifest and the preprocessing bundle, and stop on any mismatch.

    Copying the digests from the config, as this script used to do, certifies nothing: a
    record could name the frozen manifest while the numbers beside it came from a different
    one. The digests below are measured from the files this run actually read.
    """
    measured = {
        "manifest_sha256": file_sha256(project / config["split"]["manifest"]),
        "preprocessing_sha256": file_sha256(preprocessing_path(project)),
    }
    for key, digest in measured.items():
        expected = config["frozen"][key]
        if digest != expected:
            raise ValueError(f"{key}: measured {digest}, frozen {expected}")
    return measured


def _verify_artifacts(
    project: Path, stage: str, validation: dict, names: tuple[str, ...]
) -> dict[str, str]:
    """Compare every artifact digest with the one the validation record pinned.

    The record is the only evidence that the model scored here is the model that was
    selected. The reduction stage also pins its reducer and its reduced-space scaler, which
    nothing used to read, although a changed reducer changes every prediction.
    """
    measured = {}
    for name in names:
        entry = validation["models"][name]
        checks = {"model": (_model_file(project, stage, name), entry["model_sha256"])}
        for filename, path in _reducer_files(project, stage, name).items():
            checks[f"reducer/{filename}"] = (path, entry["reducer_hashes"][filename])
        if stage == "reduction":
            checks["reduced_scaler.joblib"] = (
                project / "artifacts" / stage / name / "reduced_scaler.joblib",
                entry["scaler_sha256"],
            )
        for label, (path, expected) in checks.items():
            digest = file_sha256(path)
            if digest != expected:
                raise ValueError(
                    f"{stage}/{name}/{label}: measured {digest}, validation record {expected}"
                )
            measured[f"{name}/{label}"] = digest
    return measured


def main() -> None:
    project, parsed = project_directory(
        __doc__,
        stage={"required": True, "choices": tuple(STAGE_MODELS), "help": "Stage to evaluate"},
    )
    stage = parsed.stage
    config = load_config(project)
    frozen = _verify_frozen_inputs(project, config)
    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    preprocessor = load_preprocessor(project)
    test_features, test_labels = partition(features, labels, manifest, "test")
    test_x = preprocessor.transform(test_features)

    validation_record = project / "reports" / f"{stage}_validation.json"
    validation = json.loads(validation_record.read_text(encoding="utf-8"))
    if validation["manifest_sha256"] != frozen["manifest_sha256"]:
        raise ValueError(f"{validation_record.name}: manifest digest differs from the frozen one")
    if validation["preprocessing_sha256"] != frozen["preprocessing_sha256"]:
        raise ValueError(f"{validation_record.name}: bundle digest differs from the frozen one")
    artifacts = _verify_artifacts(project, stage, validation, STAGE_MODELS[stage])
    probabilities = stage_probabilities(project, stage, test_x)
    if tuple(probabilities) != STAGE_MODELS[stage]:
        raise ValueError(f"{stage}: expected {STAGE_MODELS[stage]}, scored {tuple(probabilities)}")
    metrics = {}
    for name, frame in probabilities.items():
        scored = evaluate_model(test_labels, frame)
        metrics[name] = {
            key: value for key, value in scored.items() if key != "confusion_matrix"
        }
        metrics[name]["confusion_matrix"] = scored["confusion_matrix"].to_numpy().tolist()

    payload = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        # Measured here, not copied from config.yaml, and already checked against it.
        "manifest_sha256": frozen["manifest_sha256"],
        "preprocessing_sha256": frozen["preprocessing_sha256"],
        "validation_record_sha256": file_sha256(validation_record),
        "model_sha256": {
            name: file_sha256(_model_file(project, stage, name)) for name in probabilities
        },
        "artifact_sha256": artifacts,
        "test_sample_count": len(test_labels),
        "class_order": list(config["dataset"]["classes"]),
        "metrics": metrics,
    }
    if stage == "initial":
        payload["primary_contrast"] = paired_stratified_bootstrap(
            test_labels,
            probabilities["mlp"],
            probabilities["logistic"],
            n_resamples=config["contrast"]["n_resamples"],
            seed=config["contrast"]["seed"],
        )
    else:
        payload["exploratory_only"] = True

    path = project / "reports" / f"{stage}_test_metrics.json"
    digest = write_json(path, payload)
    for name, scored in metrics.items():
        print(
            f"{stage}/{name}: macro F1 {scored['macro_f1']:.6f}, "
            f"accuracy {scored['accuracy']:.6f}"
        )
    print(f"{path.relative_to(project)}: sha256 {digest}")


if __name__ == "__main__":
    main()
