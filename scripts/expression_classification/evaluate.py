"""Score the frozen models of one stage on the held-out test partition."""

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
    project_directory,
    read_manifest,
    write_json,
)


def _model_file(project: Path, stage: str, name: str) -> Path:
    directory = project / "artifacts" / stage / name
    if stage == "reduction":
        return directory / "classifier" / "model.joblib"
    return directory / ("model.keras" if name == "mlp" else "model.joblib")


def main() -> None:
    project, parsed = project_directory(
        __doc__,
        stage={"required": True, "choices": tuple(STAGE_MODELS), "help": "Stage to evaluate"},
    )
    stage = parsed.stage
    config = load_config(project)
    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    preprocessor = load_preprocessor(project)
    test_features, test_labels = partition(features, labels, manifest, "test")
    test_x = preprocessor.transform(test_features)

    validation_record = project / "reports" / f"{stage}_validation.json"
    probabilities = stage_probabilities(project, stage, test_x)
    metrics = {}
    for name, frame in probabilities.items():
        scored = evaluate_model(test_labels, frame)
        metrics[name] = {
            key: value for key, value in scored.items() if key != "confusion_matrix"
        }
        metrics[name]["confusion_matrix"] = scored["confusion_matrix"].to_numpy().tolist()

    payload = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": config["frozen"]["manifest_sha256"],
        "preprocessing_sha256": config["frozen"]["preprocessing_sha256"],
        "validation_record_sha256": file_sha256(validation_record),
        "model_sha256": {
            name: file_sha256(_model_file(project, stage, name)) for name in probabilities
        },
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
