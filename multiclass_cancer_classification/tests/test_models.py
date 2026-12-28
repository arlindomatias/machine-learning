import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from expression_classification.data import CLASS_ORDER
from expression_classification.models import build_autoencoder, build_mlp, predict_labels, predict_probabilities
from expression_classification.preprocessing import FeaturePreprocessor
from expression_classification.training import (
    AutoencoderReducer,
    FOREST_CANDIDATES,
    LOGISTIC_C,
    MLP_LEARNING_RATES,
    SVM_CANDIDATES,
    load_model,
    save_model,
    train_forest_candidates,
    train_logistic_candidates,
    train_mlp_candidates,
    train_svm_candidates,
    verify_frozen_inputs,
)
import expression_classification.training as training


@pytest.fixture
def partitions():
    rng = np.random.default_rng(42)
    labels = np.repeat(np.arange(5), 12)
    values = rng.normal(size=(60, 8)) + labels[:, None] * 0.8
    frame = pd.DataFrame(
        values, index=[f"sample_{n}" for n in range(60)],
        columns=[f"gene_{n}" for n in range(8)],
    )
    encoded = pd.Series(labels, index=frame.index)
    train = np.array([n for group in range(5) for n in range(group * 12, group * 12 + 8)])
    validation = np.array(
        [n for group in range(5) for n in range(group * 12 + 8, group * 12 + 12)]
    )
    return frame.iloc[train], encoded.iloc[train], frame.iloc[validation], encoded.iloc[validation]


@pytest.fixture
def frozen_inputs(partitions, tmp_path):
    train_x, _, validation_x, _ = partitions
    bundle = FeaturePreprocessor(n_features=4).fit(train_x)
    transformed_train = bundle.transform(train_x)
    transformed_validation = bundle.transform(validation_x)
    manifest = {
        "source_checksums": {"data.csv": "a" * 64, "labels.csv": "b" * 64},
        "partitions": {
            "train": {"sample_ids": train_x.index.tolist(), "count": len(train_x)},
            "validation": {
                "sample_ids": validation_x.index.tolist(), "count": len(validation_x)
            },
        },
    }
    manifest_path = tmp_path / "manifest.json"
    preprocessing_path = tmp_path / "preprocessor.joblib"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    bundle.save(preprocessing_path)
    expected = {
        "expected_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "expected_preprocessing_sha256": hashlib.sha256(
            preprocessing_path.read_bytes()
        ).hexdigest(),
    }
    return transformed_train, transformed_validation, manifest_path, preprocessing_path, expected


def test_frozen_inputs_return_verified_artifact_hashes(frozen_inputs):
    train_x, validation_x, manifest_path, preprocessing_path, expected = frozen_inputs
    hashes = verify_frozen_inputs(
        train_x, validation_x, manifest_path, preprocessing_path, **expected
    )
    assert hashes == (
        expected["expected_manifest_sha256"], expected["expected_preprocessing_sha256"]
    )


def test_verified_hashes_feed_model_metadata(frozen_inputs, partitions, tmp_path):
    train_x, validation_x, manifest_path, preprocessing_path, expected = frozen_inputs
    manifest_hash, preprocessing_hash = verify_frozen_inputs(
        train_x, validation_x, manifest_path, preprocessing_path, **expected
    )
    result = train_logistic_candidates(
        train_x, partitions[1], validation_x, partitions[3]
    )
    save_model(
        result, tmp_path / "run", split_manifest_id=manifest_hash,
        preprocessing_id=preprocessing_hash,
    )
    _, metadata = load_model(tmp_path / "run")
    assert metadata["split_manifest_id"] == manifest_hash
    assert metadata["preprocessing_id"] == preprocessing_hash


def test_frozen_inputs_reject_swaps_ids_and_features(frozen_inputs):
    train_x, validation_x, manifest_path, preprocessing_path, expected = frozen_inputs
    with pytest.raises(ValueError, match="sample IDs"):
        verify_frozen_inputs(
            validation_x, train_x, manifest_path, preprocessing_path, **expected
        )
    with pytest.raises(ValueError, match="sample IDs"):
        verify_frozen_inputs(
            train_x.iloc[::-1], validation_x, manifest_path, preprocessing_path, **expected
        )
    with pytest.raises(ValueError, match="sample IDs"):
        verify_frozen_inputs(
            train_x.rename(index={train_x.index[0]: "wrong"}), validation_x,
            manifest_path, preprocessing_path, **expected,
        )
    with pytest.raises(ValueError, match="preprocessing columns"):
        verify_frozen_inputs(
            train_x.iloc[:, ::-1], validation_x, manifest_path, preprocessing_path, **expected
        )
    with pytest.raises(ValueError, match="preprocessing columns"):
        verify_frozen_inputs(
            train_x.iloc[:, :-1], validation_x, manifest_path, preprocessing_path, **expected
        )


def test_frozen_inputs_reject_tampered_artifacts(frozen_inputs):
    train_x, validation_x, manifest_path, preprocessing_path, expected = frozen_inputs
    manifest_path.write_bytes(manifest_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="manifest SHA-256 mismatch"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )
    manifest_path.write_bytes(manifest_path.read_bytes().rstrip())
    preprocessing_path.write_bytes(preprocessing_path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="preprocessing SHA-256 mismatch"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )


def test_frozen_inputs_reject_invalid_manifest_and_bundle_state(frozen_inputs, partitions):
    train_x, validation_x, manifest_path, preprocessing_path, expected = frozen_inputs
    manifest = json.loads(manifest_path.read_text())
    manifest["source_checksums"]["data.csv"] = "invalid"
    manifest_path.write_text(json.dumps(manifest))
    expected["expected_manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="source checksums"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )
    manifest["source_checksums"]["data.csv"] = "a" * 64
    manifest["partitions"]["validation"]["sample_ids"][0] = "wrong"
    manifest_path.write_text(json.dumps(manifest))
    expected["expected_manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="sample IDs"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )
    manifest["partitions"]["validation"]["sample_ids"][0] = validation_x.index[0]
    manifest_path.write_text(json.dumps(manifest))
    expected["expected_manifest_sha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    raw_train = partitions[0]
    bundle = FeaturePreprocessor(n_features=4).fit(raw_train)
    bundle.input_columns_ = bundle.input_columns_[::-1]
    bundle.save(preprocessing_path)
    expected["expected_preprocessing_sha256"] = hashlib.sha256(
        preprocessing_path.read_bytes()
    ).hexdigest()
    with pytest.raises(ValueError, match="input columns"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )
    bundle = FeaturePreprocessor(n_features=4).fit(raw_train)
    bundle.n_features = 3
    bundle.save(preprocessing_path)
    expected["expected_preprocessing_sha256"] = hashlib.sha256(
        preprocessing_path.read_bytes()
    ).hexdigest()
    with pytest.raises(ValueError, match="dimension"):
        verify_frozen_inputs(
            train_x, validation_x, manifest_path, preprocessing_path, **expected
        )


def test_logistic_candidates_and_probability_contract(partitions):
    result = train_logistic_candidates(*partitions)
    assert result.config["C"] in LOGISTIC_C
    assert len(result.candidates) == len(LOGISTIC_C)
    assert all(record["status"] == "ok" for record in result.candidates)
    scores = [record["validation_macro_f1"] for record in result.candidates]
    expected_c = next(
        c for c, score in zip(LOGISTIC_C, scores) if score == max(scores)
    )
    assert result.config["C"] == expected_c
    assert result.versions["scikit-learn"]
    probabilities = predict_probabilities(result.model, partitions[2].iloc[::-1])
    assert probabilities.columns.tolist() == list(CLASS_ORDER)
    assert probabilities.index.equals(partitions[2].index[::-1])
    np.testing.assert_allclose(probabilities.sum(axis=1), 1, rtol=0, atol=1e-6)
    np.testing.assert_array_equal(
        predict_labels(probabilities), probabilities.to_numpy().argmax(axis=1)
    )


def test_rejects_overlapping_or_misaligned_ids(partitions):
    train_x, train_y, validation_x, validation_y = partitions
    with pytest.raises(ValueError, match="overlap"):
        train_logistic_candidates(train_x, train_y, train_x, train_y)
    with pytest.raises(ValueError, match="aligned"):
        train_logistic_candidates(train_x, train_y.iloc[::-1], validation_x, validation_y)


def test_invalid_probabilities_and_class_order(partitions):
    result = train_logistic_candidates(*partitions)
    result.model.classes_ = np.array([4, 3, 2, 1, 0])
    with pytest.raises(ValueError, match="class order"):
        predict_probabilities(result.model, partitions[2])
    bad = pd.DataFrame(
        np.full((1, 5), 0.3), index=["x"], columns=CLASS_ORDER
    )
    with pytest.raises(ValueError, match="sum"):
        predict_labels(bad)


def test_logistic_round_trip(partitions, tmp_path):
    result = train_logistic_candidates(*partitions)
    before = predict_probabilities(result.model, partitions[2])
    save_model(
        result, tmp_path / "run", split_manifest_id="split-sha",
        preprocessing_id="preprocessing-sha",
    )
    restored, metadata = load_model(tmp_path / "run")
    after = predict_probabilities(restored.model, partitions[2])
    np.testing.assert_allclose(before, after, rtol=0, atol=1e-6)
    assert metadata["class_order"] == list(CLASS_ORDER)
    assert metadata["split_manifest_id"] == "split-sha"
    assert metadata["preprocessing_id"] == "preprocessing-sha"
    assert len(json.loads((tmp_path / "run" / "metadata.json").read_text())["candidates"]) == 4


def test_ties_select_first_candidate(partitions, monkeypatch):
    monkeypatch.setattr(training, "_score", lambda *args: 0.5)
    result = train_logistic_candidates(*partitions)
    assert result.config["C"] == LOGISTIC_C[0]


def test_failed_candidate_stops_the_search(partitions, monkeypatch):
    """A candidate of a frozen grid that raises must stop the run, not be skipped.

    Skipping it would hand the choice to the grid order, because every validation score
    ties, and the run would succeed with no sign that a candidate had failed.
    """
    original = training.build_logistic

    def build(c):
        if c == LOGISTIC_C[0]:
            raise RuntimeError("synthetic failure")
        return original(c)

    monkeypatch.setattr(training, "build_logistic", build)
    with pytest.raises(RuntimeError, match="of a frozen grid failed"):
        train_logistic_candidates(*partitions)


@pytest.mark.parametrize(
    ("train", "model_type", "grid"),
    [
        (train_svm_candidates, "svm", SVM_CANDIDATES),
        (train_forest_candidates, "forest", FOREST_CANDIDATES),
    ],
)
def test_extension_grid_probability_and_persistence(
    partitions, tmp_path, train, model_type, grid,
):
    result = train(*partitions)
    assert result.model_type == model_type
    assert len(result.candidates) == len(grid)
    assert all(record["status"] == "ok" for record in result.candidates)
    assert all(isinstance(record["warnings"], list) for record in result.candidates)
    assert result.versions["scikit-learn"]
    if model_type == "svm":
        assert [(r["config"]["kernel"], r["config"]["C"]) for r in result.candidates] == list(grid)
        assert all(r["config"]["probability"] for r in result.candidates)
        assert all(
            r["config"].get("gamma") == "scale"
            for r in result.candidates if r["config"]["kernel"] == "rbf"
        )
    else:
        assert [
            (r["config"]["max_depth"], r["config"]["min_samples_leaf"])
            for r in result.candidates
        ] == list(grid)
        assert all(
            r["config"]["n_estimators"] == 500
            and r["config"]["max_features"] == "sqrt"
            and r["config"]["n_jobs"] == 1
            for r in result.candidates
        )
    before = predict_probabilities(result.model, partitions[2].iloc[::-1])
    assert before.columns.tolist() == list(CLASS_ORDER)
    assert before.index.equals(partitions[2].index[::-1])
    np.testing.assert_allclose(before.sum(axis=1), 1, rtol=0, atol=1e-6)
    save_model(
        result, tmp_path / model_type,
        split_manifest_id="a" * 64, preprocessing_id="b" * 64,
    )
    restored, metadata = load_model(tmp_path / model_type)
    assert metadata["split_manifest_id"] == "a" * 64
    assert metadata["preprocessing_id"] == "b" * 64
    assert metadata["class_order"] == list(CLASS_ORDER)
    assert restored.config == result.config
    np.testing.assert_allclose(
        before, predict_probabilities(restored.model, partitions[2].iloc[::-1]),
        rtol=0, atol=1e-6,
    )
    result.model.classes_ = np.arange(4, -1, -1)
    with pytest.raises(ValueError, match="class order"):
        predict_probabilities(result.model, partitions[2])


@pytest.mark.parametrize(
    ("train", "first"),
    [
        (train_svm_candidates, {"kernel": "linear", "C": 0.01}),
        (train_forest_candidates, {"max_depth": 20, "min_samples_leaf": 5}),
    ],
)
def test_extension_first_in_grid_ties(partitions, monkeypatch, train, first):
    monkeypatch.setattr(training, "_score", lambda *args: 0.5)
    result = train(*partitions)
    assert all(result.config[key] == value for key, value in first.items())
    assert all(record["validation_macro_f1"] == 0.5 for record in result.candidates)


@pytest.mark.parametrize(
    ("train", "builder", "first"),
    [
        (train_svm_candidates, "build_svm", ("linear", 0.01)),
        (train_forest_candidates, "build_forest", (20, 5)),
    ],
)
def test_extension_stops_on_a_failed_candidate(partitions, monkeypatch, train, builder, first):
    """The grid is frozen by a protocol, so a candidate that raises must stop the run.

    Every validation score ties at 1.000 on this dataset, so continuing would let the grid
    order silently pick the next candidate and nothing in the released report would say a
    candidate had failed.
    """
    original = getattr(training, builder)

    def failing_builder(*args):
        if args == first:
            raise RuntimeError("synthetic candidate failure")
        return original(*args)

    monkeypatch.setattr(training, builder, failing_builder)
    with pytest.raises(RuntimeError, match="of a frozen grid failed"):
        train(*partitions)


@pytest.mark.parametrize("train", [train_svm_candidates, train_forest_candidates])
def test_extension_rejects_malformed_inputs(partitions, train):
    train_x, train_y, validation_x, validation_y = partitions
    with pytest.raises(ValueError, match="aligned"):
        train(train_x, train_y.iloc[::-1], validation_x, validation_y)
    with pytest.raises(ValueError, match="overlap"):
        train(train_x, train_y, train_x, train_y)
    with pytest.raises(ValueError, match="columns differ"):
        train(train_x, train_y, validation_x.iloc[:, ::-1], validation_y)


@pytest.fixture
def autoencoder_inputs():
    rng = np.random.default_rng(42)
    train_x = pd.DataFrame(
        rng.normal(size=(100, 12)), index=[f"train_{i}" for i in range(100)],
        columns=[f"gene_{i}" for i in range(12)],
    )
    train_y = pd.Series(np.repeat(np.arange(5), 20), index=train_x.index)
    outer_x = pd.DataFrame(
        rng.normal(size=(10, 12)), index=[f"outer_{i}" for i in range(10)],
        columns=train_x.columns,
    )
    return train_x, train_y, outer_x


def test_autoencoder_rejects_malformed_training_and_transforms(autoencoder_inputs):
    train_x, train_y, _ = autoencoder_inputs
    reducer = AutoencoderReducer(n_components=3)
    with pytest.raises(ValueError, match="not been fitted"):
        reducer.transform(train_x)
    with pytest.raises(ValueError, match="align"):
        reducer.fit(train_x, train_y.iloc[::-1])
    with pytest.raises(ValueError, match="numeric"):
        reducer.fit(train_x.assign(gene_0="bad"), train_y)
    with pytest.raises(ValueError, match="finite"):
        reducer.fit(train_x.assign(gene_0=np.inf), train_y)
    with pytest.raises(ValueError, match="dimension"):
        AutoencoderReducer(n_components=13).fit(train_x, train_y)
    with pytest.raises(ValueError, match="not been fitted"):
        reducer.save("/tmp/opencode/unfitted-autoencoder")


def test_autoencoder_architecture_and_train_only_round_trip(autoencoder_inputs, tmp_path):
    tf = pytest.importorskip("tensorflow")
    train_x, train_y, outer_x = autoencoder_inputs
    autoencoder, encoder = build_autoencoder(train_x.shape[1], n_components=3)
    assert [
        layer.units for layer in autoencoder.layers if isinstance(layer, tf.keras.layers.Dense)
    ] == [256, 128, 3, 128, 256, train_x.shape[1]]
    assert [
        layer.activation.__name__ for layer in autoencoder.layers
        if isinstance(layer, tf.keras.layers.Dense)
    ] == ["relu", "relu", "linear", "relu", "relu", "linear"]
    assert encoder.output_shape[-1] == 3
    assert autoencoder.loss == "mean_squared_error"

    reducer = AutoencoderReducer(n_components=3).fit(train_x, train_y)
    assert set(reducer.internal_train_ids_).isdisjoint(reducer.internal_validation_ids_)
    assert set(reducer.internal_train_ids_ + reducer.internal_validation_ids_) == set(train_x.index)
    assert set(reducer.internal_validation_ids_).isdisjoint(outer_x.index)
    assert len(reducer.internal_validation_ids_) == 10
    assert train_y.loc[reducer.internal_validation_ids_].value_counts().sort_index().tolist() == [2] * 5
    assert reducer.selected_epoch_ == np.argmin(reducer.preliminary_history_["val_loss"]) + 1
    assert 1 <= reducer.selected_epoch_ <= 100
    assert len(reducer.final_history_["loss"]) == reducer.selected_epoch_
    reduced = reducer.transform(outer_x.iloc[::-1])
    assert reduced.columns.tolist() == ["ae_0", "ae_1", "ae_2"]
    assert reduced.index.equals(outer_x.index[::-1])
    assert np.isfinite(reduced.to_numpy()).all()
    with pytest.raises(ValueError, match="reordered"):
        reducer.transform(outer_x.iloc[:, ::-1])
    with pytest.raises(ValueError, match="numeric"):
        reducer.transform(outer_x.assign(gene_0="bad"))
    with pytest.raises(ValueError, match="finite"):
        reducer.transform(outer_x.assign(gene_0=np.nan))

    reducer.save(tmp_path / "reducer")
    metadata = json.loads((tmp_path / "reducer" / "metadata.json").read_text())
    assert metadata["input_columns"] == train_x.columns.tolist()
    assert metadata["internal_validation_ids"] == reducer.internal_validation_ids_
    assert metadata["selected_epoch"] == reducer.selected_epoch_
    loaded = AutoencoderReducer.load(tmp_path / "reducer")
    np.testing.assert_allclose(
        reduced, loaded.transform(outer_x.iloc[::-1]), rtol=0, atol=1e-6
    )


def test_mlp_architecture_and_training(partitions, tmp_path):
    tf = pytest.importorskip("tensorflow")
    train_x, train_y, validation_x, validation_y = partitions
    model = build_mlp(train_x.shape[1], MLP_LEARNING_RATES[0])
    assert [layer.units for layer in model.layers if isinstance(layer, tf.keras.layers.Dense)] == [
        256, 128, 64, 5,
    ]
    assert [layer.rate for layer in model.layers if isinstance(layer, tf.keras.layers.Dropout)] == [
        0.4, 0.3,
    ]
    result = train_mlp_candidates(*partitions)
    assert len(result.candidates) == 2
    assert all(record["history"]["val_loss"] for record in result.candidates)
    probabilities = predict_probabilities(result.model, validation_x)
    assert probabilities.columns.tolist() == list(CLASS_ORDER)
    np.testing.assert_allclose(probabilities.sum(axis=1), 1, rtol=0, atol=1e-6)
    save_model(
        result, tmp_path / "mlp", split_manifest_id="split-sha",
        preprocessing_id="preprocessing-sha",
    )
    restored, _ = load_model(tmp_path / "mlp")
    np.testing.assert_allclose(
        probabilities,
        predict_probabilities(restored.model, validation_x),
        rtol=0, atol=1e-6,
    )
