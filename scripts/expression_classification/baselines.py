"""Descriptive baselines on the frozen partitions, scored after the test release.

These exist to answer "how hard is the task", which the released comparison never asked.
Nothing here is a candidate: no baseline competes for selection, none was tuned, and none
is preprocessed through the frozen bundle. They read the raw matrix and the frozen split
only, so a baseline can be read as the floor the six released pipelines stand on.
"""

import numpy as np
import pandas as pd
from sklearn.feature_selection import f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.neighbors import NearestCentroid
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from expression_classification.data import CLASS_ORDER

DESCRIPTIONS = {
    "majority": "Predict the most frequent training class for every sample",
    "one_gene": "One gene, {leaves_minus_one} thresholds; the gene with the best training fit "
    "among the {candidates} highest ANOVA F",
    "centroid_all": "Nearest centroid on all {n_features:,} raw features, nothing fitted but "
    "the class means",
    "logistic_variance": "Logistic regression, C = {logistic_c}, on the {n_genes} "
    "highest-variance training genes",
}


def _scores(truth: np.ndarray, predicted: np.ndarray) -> dict:
    return {
        "macro_f1": float(f1_score(truth, predicted, labels=CLASS_ORDER, average="macro", zero_division=0)),
        "accuracy": float(accuracy_score(truth, predicted)),
        "errors": int((predicted != truth).sum()),
        "test_samples": int(len(truth)),
    }


def compute_baselines(
    features: pd.DataFrame,
    labels: pd.Series,
    manifest: dict,
    *,
    seed: int = 42,
    candidates: int = 200,
    leaves: int = 5,
    n_genes: int = 10,
    logistic_c: float = 1.0,
) -> pd.DataFrame:
    """Score every baseline on the frozen test partition, training on the train partition."""
    if not features.index.equals(labels.index):
        raise ValueError("Features and labels must have aligned sample IDs")
    if set(labels.unique()) != set(CLASS_ORDER):
        raise ValueError(f"Expected exactly these classes: {CLASS_ORDER}")
    if leaves < 2 or candidates < 1 or n_genes < 1:
        raise ValueError("Baseline sizes must be positive and allow at least two leaves")

    train_ids = manifest["partitions"]["train"]["sample_ids"]
    test_ids = manifest["partitions"]["test"]["sample_ids"]
    if set(train_ids) & set(test_ids):
        raise ValueError("Train and test partitions overlap")

    values = features.to_numpy(dtype=np.float32)
    positions = features.index.get_indexer
    train, test = positions(train_ids), positions(test_ids)
    if (train < 0).any() or (test < 0).any():
        raise ValueError("The manifest names sample IDs absent from the matrix")
    truth = labels.to_numpy()
    y_train, y_test = truth[train], truth[test]

    informative = np.flatnonzero(values[train].std(axis=0) > 0)
    if not len(informative):
        raise ValueError("No training feature varies")

    rows = {}
    rows["majority"] = _scores(
        y_test, np.full(len(test), pd.Series(y_train).mode()[0], dtype=object)
    )

    # One gene, chosen by its own training fit among the highest ANOVA F. The choice uses
    # training labels only, which is the most generous reading of a single-gene baseline.
    scores = np.nan_to_num(f_classif(values[train][:, informative], y_train)[0])
    ranked = informative[np.argsort(-scores, kind="stable")[:candidates]]
    fits = [
        DecisionTreeClassifier(max_leaf_nodes=leaves, random_state=seed)
        .fit(values[train][:, [column]], y_train)
        .score(values[train][:, [column]], y_train)
        for column in ranked
    ]
    gene = [int(ranked[int(np.argmax(fits))])]
    tree = DecisionTreeClassifier(max_leaf_nodes=leaves, random_state=seed)
    rows["one_gene"] = _scores(
        y_test, tree.fit(values[train][:, gene], y_train).predict(values[test][:, gene])
    )
    rows["one_gene"]["detail"] = f"gene {features.columns[gene[0]]}"

    rows["centroid_all"] = _scores(
        y_test, NearestCentroid().fit(values[train], y_train).predict(values[test])
    )

    variance = np.argsort(-values[train].var(axis=0), kind="stable")[:n_genes]
    scaler = StandardScaler().fit(values[train][:, variance])
    logistic = LogisticRegression(C=logistic_c, max_iter=5000).fit(
        scaler.transform(values[train][:, variance]), y_train
    )
    rows["logistic_variance"] = _scores(
        y_test, logistic.predict(scaler.transform(values[test][:, variance]))
    )

    sizes = {
        "majority": 0,
        "one_gene": 1,
        "centroid_all": int(values.shape[1]),
        "logistic_variance": int(n_genes),
    }
    detail = {
        "leaves_minus_one": leaves - 1,
        "candidates": candidates,
        "n_features": values.shape[1],
        "n_genes": n_genes,
        "logistic_c": logistic_c,
    }
    return pd.DataFrame(
        [
            {
                "baseline": name,
                "description": DESCRIPTIONS[name].format(**detail),
                "features": sizes[name],
                "macro_f1": row["macro_f1"],
                "accuracy": row["accuracy"],
                "errors": row["errors"],
                "test_samples": row["test_samples"],
                "detail": row.get("detail", ""),
            }
            for name, row in rows.items()
        ]
    )
