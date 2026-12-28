"""Score every FS01 descriptor raw, with no fitting, on the development structures.

This is the baseline that sits between class prevalence and a fitted model: a descriptor used
directly as a ranking score. Nothing is fitted, no fold is needed and no threshold is chosen,
so only rank metrics are defined; a raw descriptor is not a probability and has no Brier score.
The sign is chosen per descriptor so that ROC-AUC >= 0.5, which costs one bit of label
information and is the most generous reading of a no-model baseline.

Descriptive and added after the comparison was released. It fits nothing, selects nothing and
is read by no rule other than the report.
"""

import logging

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def descriptor_names(dictionary_path, representation):
    frame = pd.read_csv(dictionary_path, sep="\t", keep_default_na=False)
    selected = frame.query("feature_set == @representation").sort_values("column_index")
    if selected.empty:
        raise ValueError(f"No descriptors recorded for {representation}")
    if not selected.column_index.equals(pd.Series(range(len(selected)), index=selected.index)):
        raise ValueError(f"{representation}: column_index is not a gapless range from zero")
    return selected.feature_name.tolist()


def main(sm):
    logging.basicConfig(filename=sm.log[0], level=logging.INFO, filemode="w")
    representation = sm.params.representation
    development = pd.read_csv(sm.input.development, sep="\t", keep_default_na=False)
    names = descriptor_names(sm.input.dictionary, representation)
    matrix = np.load(sm.input.matrix, mmap_mode="r", allow_pickle=False)
    if matrix.shape[1] != len(names):
        raise ValueError(f"{representation}: {matrix.shape[1]} columns, {len(names)} names")

    values = np.asarray(matrix[development.row_index.to_numpy()], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{representation}: non-finite descriptor values")
    y = development.y.to_numpy()
    if set(np.unique(y)) != {0, 1}:
        raise ValueError("Development labels must be binary")
    logging.info("%d structures, %d positive (%.1f%%)", len(y), y.sum(), 100 * y.mean())

    rows = []
    for column, name in enumerate(names):
        score = values[:, column]
        auc = roc_auc_score(y, score)
        sign = 1 if auc >= 0.5 else -1
        rows.append({
            "representation": representation,
            "descriptor": name,
            "sign": sign,
            "roc_auc_raw": auc,
            "roc_auc": roc_auc_score(y, sign * score),
            "average_precision": average_precision_score(y, sign * score),
            "n": len(y),
            "n_positive": int(y.sum()),
            "n_negative": int(len(y) - y.sum()),
        })
    table = pd.DataFrame(rows).sort_values("roc_auc", ascending=False, ignore_index=True)
    table.to_csv(sm.output.table, sep="\t", index=False)
    logging.info("Best single descriptor: %s, ROC-AUC %.4f",
                 table.descriptor.iloc[0], table.roc_auc.iloc[0])


main(snakemake)  # noqa: F821
