import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal
from sklearn.exceptions import NotFittedError

from expression_classification.preprocessing import FeaturePreprocessor, PCAReducer


@pytest.fixture
def training():
    return pd.DataFrame(
        {
            "gene_low": [0.0, 0.0, 0.0, 0.0],
            "gene_first_tie": [0.0, 2.0, 0.0, 2.0],
            "gene_high": [0.0, 4.0, 0.0, 4.0],
            "gene_second_tie": [2.0, 0.0, 2.0, 0.0],
        },
        index=pd.Index(["s0", "s1", "s2", "s3"], name="sample_id"),
    )


def test_population_variance_rank_and_original_order_ties(training):
    preprocessor = FeaturePreprocessor(n_features=3).fit(training)
    assert preprocessor.input_columns_ == training.columns.tolist()
    assert preprocessor.selected_columns_ == [
        "gene_high",
        "gene_first_tie",
        "gene_second_tie",
    ]
    assert preprocessor.selected_indices_.tolist() == [2, 1, 3]
    np.testing.assert_allclose(preprocessor.scaler_.var_, [4, 1, 1])
    output = preprocessor.transform(training)
    assert output.columns.tolist() == preprocessor.selected_columns_
    assert output.index.equals(training.index)
    assert np.isfinite(output.to_numpy()).all()


def test_training_only_selection_and_scaler_statistics(training):
    validation = training.iloc[:2].copy()
    validation.loc["s0", "gene_low"] = 1000000
    test = training.iloc[2:].copy()
    test.loc["s2", "gene_low"] = -1000000

    preprocessor = FeaturePreprocessor(n_features=2).fit(training)
    columns = preprocessor.selected_columns_.copy()
    means = preprocessor.scaler_.mean_.copy()
    variances = preprocessor.scaler_.var_.copy()
    preprocessor.transform(validation)
    preprocessor.transform(test)

    assert preprocessor.selected_columns_ == columns == ["gene_high", "gene_first_tie"]
    np.testing.assert_allclose(preprocessor.scaler_.mean_, means)
    np.testing.assert_allclose(preprocessor.scaler_.var_, variances)
    np.testing.assert_allclose(means, [2, 1])
    np.testing.assert_allclose(variances, [4, 1])
    assert FeaturePreprocessor(n_features=2).fit(training).selected_columns_ == columns


@pytest.mark.parametrize("change", ["missing", "extra", "reordered"])
def test_transform_rejects_changed_schema(training, change):
    preprocessor = FeaturePreprocessor(n_features=2).fit(training)
    if change == "missing":
        changed = training.drop(columns="gene_low")
    elif change == "extra":
        changed = training.assign(gene_new=0)
    else:
        changed = training[training.columns[::-1]]
    with pytest.raises(ValueError, match="missing, extra, or reordered"):
        preprocessor.transform(changed)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("stage", ["fit", "transform"])
def test_nonfinite_inputs_fail(training, value, stage):
    changed = training.copy()
    changed.loc["s0", "gene_low"] = value
    preprocessor = FeaturePreprocessor(n_features=2)
    if stage == "transform":
        preprocessor.fit(training)
    with pytest.raises(ValueError, match="finite"):
        if stage == "fit":
            preprocessor.fit(changed)
        else:
            preprocessor.transform(changed)


@pytest.mark.parametrize("stage", ["fit", "transform"])
def test_nonnumeric_inputs_fail(training, stage):
    changed = training.copy()
    changed["gene_low"] = changed["gene_low"].astype(object)
    changed.loc["s0", "gene_low"] = "bad"
    preprocessor = FeaturePreprocessor(n_features=2)
    if stage == "transform":
        preprocessor.fit(training)
    with pytest.raises(ValueError, match="numeric"):
        if stage == "fit":
            preprocessor.fit(changed)
        else:
            preprocessor.transform(changed)


@pytest.mark.parametrize("n_features", [0, -1, 5, 1.5])
def test_invalid_n_features(training, n_features):
    with pytest.raises(ValueError, match="n_features"):
        FeaturePreprocessor(n_features=n_features).fit(training)


def test_fit_transform_matches_explicit_transform(training):
    preprocessor = FeaturePreprocessor(n_features=2)
    output = preprocessor.fit_transform(training)
    assert_frame_equal(output, preprocessor.transform(training))


def test_save_load_preserves_transform_and_bundle(training, tmp_path):
    preprocessor = FeaturePreprocessor(n_features=2).fit(training)
    path = tmp_path / "preprocessor.joblib"
    preprocessor.save(path)
    restored = FeaturePreprocessor.load(path)
    assert restored.input_columns_ == preprocessor.input_columns_
    assert restored.selected_columns_ == preprocessor.selected_columns_
    np.testing.assert_array_equal(restored.selected_indices_, preprocessor.selected_indices_)
    np.testing.assert_allclose(restored.scaler_.mean_, preprocessor.scaler_.mean_)
    assert_frame_equal(restored.transform(training), preprocessor.transform(training))


def test_unfitted_bundle_cannot_transform_or_save(training, tmp_path):
    preprocessor = FeaturePreprocessor(n_features=2)
    with pytest.raises(NotFittedError):
        preprocessor.transform(training)
    with pytest.raises(NotFittedError):
        preprocessor.save(tmp_path / "unfitted.joblib")


def test_pca_output_names_index_and_determinism(training):
    first = PCAReducer(n_components=2).fit_transform(training)
    second = PCAReducer(n_components=2).fit_transform(training)
    assert first.columns.tolist() == ["pc_0", "pc_1"]
    assert first.index.equals(training.index)
    assert np.isfinite(first.to_numpy()).all()
    assert_frame_equal(first, second)


def test_pca_uses_training_only(training):
    reducer = PCAReducer(n_components=2).fit(training)
    means = reducer.pca_.mean_.copy()
    components = reducer.pca_.components_.copy()
    validation = training.iloc[:2].copy()
    baseline = reducer.transform(validation)
    validation.loc["s0", "gene_high"] = 10000
    changed = reducer.transform(validation)
    assert not np.array_equal(baseline.to_numpy(), changed.to_numpy())
    np.testing.assert_array_equal(reducer.pca_.mean_, means)
    np.testing.assert_array_equal(reducer.pca_.components_, components)
    assert reducer.input_columns_ == training.columns.tolist()


@pytest.mark.parametrize("change", ["missing", "extra", "reordered"])
def test_pca_rejects_changed_schema(training, change):
    reducer = PCAReducer(n_components=2).fit(training)
    if change == "missing":
        changed = training.drop(columns="gene_low")
    elif change == "extra":
        changed = training.assign(gene_new=0)
    else:
        changed = training[training.columns[::-1]]
    with pytest.raises(ValueError, match="missing, extra, or reordered"):
        reducer.transform(changed)


@pytest.mark.parametrize("stage", ["fit", "transform"])
@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, "bad"])
def test_pca_rejects_nonfinite_or_nonnumeric(training, stage, value):
    changed = training.copy()
    if isinstance(value, str):
        changed["gene_low"] = changed["gene_low"].astype(object)
    changed.loc["s0", "gene_low"] = value
    reducer = PCAReducer(n_components=2)
    if stage == "transform":
        reducer.fit(training)
    with pytest.raises(ValueError, match="finite|numeric"):
        if stage == "fit":
            reducer.fit(changed)
        else:
            reducer.transform(changed)


@pytest.mark.parametrize("components", [0, -1, 5, 1.5, True])
def test_pca_rejects_invalid_component_count(training, components):
    with pytest.raises(ValueError, match="n_components"):
        PCAReducer(n_components=components).fit(training)
    with pytest.raises(ValueError, match="n_components"):
        PCAReducer(n_components=3).fit(training.iloc[:2])


def test_pca_save_load_equivalence(training, tmp_path):
    reducer = PCAReducer(n_components=2).fit(training)
    path = tmp_path / "pca.joblib"
    reducer.save(path)
    restored = PCAReducer.load(path)
    assert restored.input_columns_ == reducer.input_columns_
    assert restored.pca_.svd_solver == "full"
    assert restored.pca_.random_state == 42
    assert_frame_equal(restored.transform(training), reducer.transform(training))


def test_pca_unfitted_cannot_transform_or_save(training, tmp_path):
    reducer = PCAReducer(n_components=2)
    with pytest.raises(NotFittedError):
        reducer.transform(training)
    with pytest.raises(NotFittedError):
        reducer.save(tmp_path / "unfitted.joblib")
