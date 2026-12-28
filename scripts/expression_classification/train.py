"""Train the frozen candidates of one stage using training and validation only."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from expression_classification.preprocessing import PCAReducer  # noqa: E402
from expression_classification.project import (  # noqa: E402
    encode_labels,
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
from expression_classification.training import (  # noqa: E402
    AutoencoderReducer,
    save_model,
    train_forest_candidates,
    train_logistic_candidates,
    train_mlp_candidates,
    train_svm_candidates,
    verify_frozen_inputs,
)

STAGES = ("initial", "extension", "reduction")


def _record(result, directory: Path, extra: dict | None = None) -> dict:
    """Summarize one trained model for the stage validation record."""
    model_file = "model.keras" if result.model_type == "mlp" else "model.joblib"
    record = dict(extra or {})
    record.update(
        selected_config=result.config,
        candidates=result.candidates,
        versions=result.versions,
        model_sha256=file_sha256(directory / model_file),
    )
    return record


def _reduce(reduced_train, reduced_validation, directory: Path):
    """Standardize reduced features using the training partition only."""
    scaler = StandardScaler().fit(reduced_train)
    scaler_path = directory / "reduced_scaler.joblib"
    joblib.dump(scaler, scaler_path)
    frames = [
        pd.DataFrame(scaler.transform(frame), index=frame.index, columns=frame.columns)
        for frame in (reduced_train, reduced_validation)
    ]
    return frames[0], frames[1], file_sha256(scaler_path)


def main() -> None:
    project, parsed = project_directory(
        __doc__, stage={"required": True, "choices": STAGES, "help": "Training stage to run"}
    )
    stage = parsed.stage
    config = load_config(project)
    grids = config["candidates"]

    features, labels = load_expression(project, config)
    manifest = read_manifest(project, config)
    preprocessor = load_preprocessor(project)
    train_features, train_labels = partition(features, labels, manifest, "train")
    validation_features, validation_labels = partition(features, labels, manifest, "validation")
    train_x = preprocessor.transform(train_features)
    validation_x = preprocessor.transform(validation_features)
    manifest_id, preprocessing_id = verify_frozen_inputs(
        train_x,
        validation_x,
        project / config["split"]["manifest"],
        preprocessing_path(project),
        expected_manifest_sha256=config["frozen"]["manifest_sha256"],
        expected_preprocessing_sha256=config["frozen"]["preprocessing_sha256"],
    )
    train_y = encode_labels(train_labels)
    validation_y = encode_labels(validation_labels)
    identifiers = {"split_manifest_id": manifest_id, "preprocessing_id": preprocessing_id}

    stage_directory = project / "artifacts" / stage
    models: dict[str, dict] = {}
    payload = {"manifest_sha256": manifest_id, "preprocessing_sha256": preprocessing_id}

    if stage == "initial":
        plan = (
            ("logistic", train_logistic_candidates, tuple(grids["logistic_c"])),
            ("mlp", train_mlp_candidates, tuple(grids["mlp_learning_rate"])),
        )
        for name, train_candidates, grid in plan:
            result = train_candidates(train_x, train_y, validation_x, validation_y, grid=grid)
            directory = stage_directory / name
            save_model(result, directory, **identifiers)
            models[name] = _record(result, directory)

    elif stage == "extension":
        plan = (
            ("svm", train_svm_candidates, tuple(tuple(item) for item in grids["svm"])),
            ("forest", train_forest_candidates, tuple(tuple(item) for item in grids["forest"])),
        )
        for name, train_candidates, grid in plan:
            result = train_candidates(train_x, train_y, validation_x, validation_y, grid=grid)
            directory = stage_directory / name
            save_model(result, directory, **identifiers)
            models[name] = _record(result, directory)
        payload["exploratory_test_only"] = True

    else:
        components = config["reduction"]["n_components"]
        grid = tuple(grids["logistic_c"])

        directory = stage_directory / "pca"
        directory.mkdir(parents=True, exist_ok=True)
        pca = PCAReducer(n_components=components).fit(train_x)
        reducer_path = directory / "reducer.joblib"
        pca.save(reducer_path)
        reduced_train, reduced_validation, scaler_digest = _reduce(
            pca.transform(train_x), pca.transform(validation_x), directory
        )
        result = train_logistic_candidates(
            reduced_train, train_y, reduced_validation, validation_y, grid=grid
        )
        classifier_directory = directory / "classifier"
        save_model(result, classifier_directory, **identifiers)
        models["pca"] = _record(
            result,
            classifier_directory,
            {
                "reducer": {"n_components": components, "svd_solver": "full", "seed": 42},
                "reducer_hashes": {"reducer.joblib": file_sha256(reducer_path)},
                "scaler_sha256": scaler_digest,
            },
        )

        directory = stage_directory / "autoencoder"
        directory.mkdir(parents=True, exist_ok=True)
        autoencoder = AutoencoderReducer(n_components=components).fit(train_x, train_y)
        autoencoder.save(directory / "reducer")
        reduced_train, reduced_validation, scaler_digest = _reduce(
            autoencoder.transform(train_x), autoencoder.transform(validation_x), directory
        )
        result = train_logistic_candidates(
            reduced_train, train_y, reduced_validation, validation_y, grid=grid
        )
        classifier_directory = directory / "classifier"
        save_model(result, classifier_directory, **identifiers)
        models["autoencoder"] = _record(
            result,
            classifier_directory,
            {
                "reducer": {
                    "n_components": components,
                    "internal_seed": 42,
                    "internal_train_count": len(autoencoder.internal_train_ids_),
                    "internal_validation_ids": autoencoder.internal_validation_ids_,
                    "selected_epoch": autoencoder.selected_epoch_,
                },
                "reducer_hashes": {
                    name: file_sha256(directory / "reducer" / name)
                    for name in ("encoder.keras", "metadata.json")
                },
                "scaler_sha256": scaler_digest,
            },
        )
        payload["exploratory_test_only"] = True
        payload["reduced_space_scaling"] = (
            "StandardScaler fit on reduced training features only"
        )

    payload["models"] = models
    path = project / "reports" / f"{stage}_validation.json"
    digest = write_json(path, payload)
    for name, record in models.items():
        best = max(
            (item.get("validation_macro_f1", -1) for item in record["candidates"]), default=-1
        )
        print(f"{stage}/{name}: validation macro F1 {best:.6f}, config {record['selected_config']}")
    print(f"{path.relative_to(project)}: sha256 {digest}")


if __name__ == "__main__":
    main()
