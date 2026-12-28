"""Labeled confusion matrix plots."""

import numpy as np
import pandas as pd

from src.data import CLASS_ORDER


def plot_confusion_matrix(matrix: pd.DataFrame):
    """Return a figure displaying the five-class confusion matrix."""
    if not isinstance(matrix, pd.DataFrame) or matrix.index.tolist() != list(CLASS_ORDER) or matrix.columns.tolist() != list(CLASS_ORDER):
        raise ValueError("Confusion matrix must have CLASS_ORDER on both axes")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots()
    axis.imshow(matrix.to_numpy(), cmap="Blues")
    axis.set(
        xticks=np.arange(len(CLASS_ORDER)),
        yticks=np.arange(len(CLASS_ORDER)),
        xticklabels=CLASS_ORDER,
        yticklabels=CLASS_ORDER,
        xlabel="Predicted class",
        ylabel="True class",
    )
    for row in range(len(CLASS_ORDER)):
        for column in range(len(CLASS_ORDER)):
            axis.text(column, row, str(matrix.iat[row, column]), ha="center", va="center")
    figure.tight_layout()
    return figure
