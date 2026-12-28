import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from expression_classification.data import CLASS_ORDER
from expression_classification.evaluation import evaluate_model, paired_stratified_bootstrap


@pytest.fixture
def predictions():
    ids = pd.Index([f"s{i}" for i in range(10)], name="sample_id")
    labels = pd.Series(list(CLASS_ORDER) * 2, index=ids)
    predicted = [0, 1, 2, 3, 4, 1, 0, 2, 4, 3]
    probabilities = pd.DataFrame(
        np.eye(5)[predicted], index=ids, columns=CLASS_ORDER
    )
    return labels, probabilities


def test_metrics_and_labeled_confusion_matrix(predictions):
    labels, probabilities = predictions
    result = evaluate_model(labels, probabilities)
    assert result["accuracy"] == pytest.approx(0.6)
    assert result["macro_f1"] == pytest.approx(0.6)
    assert result["undefined_metrics"] == "zero_division=0"
    assert result["per_class"]["BRCA"] == {
        "precision": 0.5, "recall": 0.5, "f1": 0.5, "support": 2
    }
    assert result["per_class"]["KIRC"]["f1"] == 1
    expected = pd.DataFrame(
        [[1, 1, 0, 0, 0], [1, 1, 0, 0, 0], [0, 0, 2, 0, 0],
         [0, 0, 0, 1, 1], [0, 0, 0, 1, 1]],
        index=pd.Index(CLASS_ORDER, name="true"),
        columns=pd.Index(CLASS_ORDER, name="predicted"),
    )
    assert_frame_equal(result["confusion_matrix"], expected)


def test_undefined_class_metrics_are_zero(predictions):
    labels, probabilities = predictions
    probabilities.loc[:, :] = np.eye(5)[np.zeros(10, dtype=int)]
    metrics = evaluate_model(labels, probabilities)
    assert metrics["per_class"]["COAD"]["precision"] == 0
    assert metrics["per_class"]["COAD"]["f1"] == 0
    assert metrics["per_class"]["COAD"]["support"] == 2


@pytest.mark.parametrize("change, message", [
    ("missing_column", "CLASS_ORDER"),
    ("reordered_columns", "CLASS_ORDER"),
    ("extra_column", "CLASS_ORDER"),
    ("non_numeric", "numeric"),
    ("nan", "finite"),
    ("infinity", "finite"),
    ("negative", "within"),
    ("too_large", "within"),
    ("bad_sum", "sum to 1"),
])
def test_probability_schema_rejected(predictions, change, message):
    labels, probabilities = predictions
    probabilities = probabilities.copy()
    if change == "missing_column":
        probabilities = probabilities.drop(columns="PRAD")
    elif change == "reordered_columns":
        probabilities = probabilities[list(CLASS_ORDER)[::-1]]
    elif change == "extra_column":
        probabilities["extra"] = 0
    elif change == "non_numeric":
        probabilities = probabilities.astype(object)
        probabilities.iloc[0, 0] = "bad"
    else:
        probabilities.iloc[0, :] = [1, 0, 0, 0, 0]
        probabilities.iloc[0, 0] = {
            "nan": np.nan, "infinity": np.inf, "negative": -0.01,
            "too_large": 1.01, "bad_sum": 0.999,
        }[change]
    with pytest.raises(ValueError, match=message):
        evaluate_model(labels, probabilities)


@pytest.mark.parametrize("change", ["shuffled", "missing", "duplicate", "empty"])
def test_sample_alignment_rejected(predictions, change):
    labels, probabilities = predictions
    if change == "shuffled":
        probabilities = probabilities.iloc[::-1]
    elif change == "missing":
        probabilities = probabilities.rename(index={"s0": "other"})
    elif change == "duplicate":
        probabilities.index = probabilities.index.to_list()[:-1] + ["s0"]
    else:
        labels.index = labels.index.to_list()[:-1] + [""]
        probabilities.index = labels.index.copy()
    with pytest.raises(ValueError, match="[Ss]ample ID"):
        evaluate_model(labels, probabilities)


def test_invalid_labels_and_duplicate_label_ids(predictions):
    labels, probabilities = predictions
    bad = labels.copy()
    bad.iloc[0] = "OTHER"
    with pytest.raises(ValueError, match="classes"):
        evaluate_model(bad, probabilities)
    bad = labels.copy()
    bad.index = bad.index.to_list()[:-1] + ["s0"]
    with pytest.raises(ValueError, match="unique"):
        evaluate_model(bad, probabilities)


def test_bootstrap_deterministic_and_paired(predictions):
    labels, logistic = predictions
    mlp = pd.DataFrame(
        np.eye(5)[[CLASS_ORDER.index(value) for value in labels]],
        index=labels.index, columns=CLASS_ORDER,
    )
    first = paired_stratified_bootstrap(labels, mlp, logistic, n_resamples=100, seed=7)
    second = paired_stratified_bootstrap(labels, mlp, logistic, n_resamples=100, seed=7)
    assert first == second
    assert first["point_difference"] == pytest.approx(0.4)
    assert first["ci_lower"] <= first["point_difference"] <= first["ci_upper"]
    identical = paired_stratified_bootstrap(labels, logistic, logistic, n_resamples=25)
    assert identical["point_difference"] == identical["ci_lower"] == identical["ci_upper"] == 0
    with pytest.raises(ValueError, match="sample ID"):
        paired_stratified_bootstrap(labels, mlp, logistic.iloc[::-1])
    with pytest.raises(ValueError, match="n_resamples"):
        paired_stratified_bootstrap(labels, mlp, logistic, n_resamples=0)


def test_bootstrap_preserves_each_class_count(predictions, monkeypatch):
    labels, probabilities = predictions
    observed = []
    import expression_classification.evaluation as evaluation

    original = evaluation.f1_score

    def inspect(truth, predicted, **kwargs):
        if len(observed) >= 2:
            observed.append(tuple(np.count_nonzero(truth == name) for name in CLASS_ORDER))
        else:
            observed.append(None)
        return original(truth, predicted, **kwargs)

    monkeypatch.setattr(evaluation, "f1_score", inspect)
    paired_stratified_bootstrap(labels, probabilities, probabilities, n_resamples=8)
    assert observed[2:] == [(2, 2, 2, 2, 2)] * 16


def test_labeled_figure(predictions):
    plt = pytest.importorskip("matplotlib.pyplot")
    from expression_classification.figures import plot_confusion_matrix

    figure = plot_confusion_matrix(evaluate_model(*predictions)["confusion_matrix"])
    axis = figure.axes[0]
    assert axis.get_xlabel() == "Predicted class"
    assert axis.get_ylabel() == "True class"
    assert [tick.get_text() for tick in axis.get_xticklabels()] == list(CLASS_ORDER)
    plt.close(figure)
