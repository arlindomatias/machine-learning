import numpy as np
import pandas as pd

from expression_classification.data import CLASS_ORDER, split_dataset
from expression_classification.evaluation import evaluate_model, paired_stratified_bootstrap
from expression_classification.preprocessing import FeaturePreprocessor


def test_synthetic_split_preprocessing_and_evaluation():
    ids = pd.Index([f"synthetic_{i:03d}" for i in range(100)], name="sample_id")
    labels = pd.Series([CLASS_ORDER[i % 5] for i in range(100)], index=ids)
    features = pd.DataFrame(
        {
            "gene_a": np.arange(100, dtype=float),
            "gene_b": np.arange(100, dtype=float) % 7,
            "gene_c": np.arange(100, dtype=float) * 3,
        },
        index=ids,
    )
    splits = split_dataset(features, labels)
    assert len(set().union(*(set(group) for group in splits.values()))) == 100
    assert sum(map(len, splits.values())) == 100
    processor = FeaturePreprocessor(n_features=2).fit(features.loc[splits["train"]])
    selected = processor.selected_columns_.copy()
    means = processor.scaler_.mean_.copy()
    held_out = features.loc[splits["test"]].copy()
    held_out.iloc[:, :] = -10000
    transformed = processor.transform(held_out)
    assert transformed.columns.tolist() == selected
    assert transformed.index.tolist() == splits["test"]
    assert processor.selected_columns_ == selected
    np.testing.assert_array_equal(processor.scaler_.mean_, means)

    truth = labels.loc[splits["validation"]]
    perfect = pd.DataFrame(
        np.eye(5)[[CLASS_ORDER.index(label) for label in truth]],
        index=truth.index, columns=CLASS_ORDER,
    )
    baseline = pd.DataFrame(
        np.eye(5)[np.zeros(len(truth), dtype=int)],
        index=truth.index, columns=CLASS_ORDER,
    )
    assert evaluate_model(truth, perfect)["macro_f1"] == 1
    assert paired_stratified_bootstrap(truth, perfect, baseline, n_resamples=20)["point_difference"] > 0
