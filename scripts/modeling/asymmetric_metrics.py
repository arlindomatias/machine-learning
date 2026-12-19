"""Joint similarity and class-specific confidence diagnostics."""

from itertools import product

import numpy as np
import pandas as pd

if __package__:
    from .abstention_metrics import _unit_interval, evaluate
else:
    from abstention_metrics import _unit_interval, evaluate


def evaluate_asymmetric(y, p, similarity, folds, similarity_grid, confidence_grid):
    """Evaluate the similarity × positive × negative grid, including equal cutoffs.

    Confidence is max(p, 1 - p). The predicted class picks its cutoff, with
    p == 0.5 predicting positive. Both comparisons are inclusive. Pooled and
    fold metrics follow abstention_metrics.evaluate.
    """
    p = _unit_interval(p, "p")
    similarity = _unit_interval(similarity, "similarity")
    similarity_grid = _unit_interval(similarity_grid, "similarity_grid")
    confidence_grid = _unit_interval(confidence_grid, "confidence_grid")
    if p.shape != similarity.shape:
        raise ValueError("Expected y, p, similarity, and folds to have the same shape")

    predicted_positive = p >= 0.5
    confidence = np.maximum(p, 1 - p)
    frames = []
    for min_similarity, min_positive, min_negative in product(
        similarity_grid, confidence_grid, confidence_grid
    ):
        min_confidence = np.where(predicted_positive, min_positive, min_negative)
        keep = (similarity >= min_similarity) & (confidence >= min_confidence)

        # A binary similarity gate preserves the exact mask even at a zero cutoff.
        frame = evaluate(y, p, keep, folds, similarity_grid=[1], confidence_grid=[0])
        frame["min_similarity"] = min_similarity
        frame["min_confidence"] = min_positive
        frame.insert(2, "min_negative_confidence", min_negative)
        frames.append(frame)

    table = pd.concat(frames, ignore_index=True)
    return table.rename(columns={"min_confidence": "min_positive_confidence"})
