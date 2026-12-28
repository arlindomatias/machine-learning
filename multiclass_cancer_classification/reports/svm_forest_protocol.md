# SVM and random forest extension protocol

Recorded: 2026-12-28.
Status: frozen before extension training.
Purpose: exploratory comparison with the initial models.

## Inputs

- Reuse `../data/split_manifest.json` unchanged.
- Reuse the fitted training-only preprocessing bundle.
- Verify both frozen SHA-256 values before training.
- Use the same 1,000 selected features and class encoding.
- Train with training samples only.
- Select each model using validation macro F1.
- Never refit using validation or test samples.

Manifest SHA-256: `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`.
Preprocessing SHA-256: `42a8835640889093dbcc691f63a1d8b1879fcba646e478bc6124601c13c5ca12`.

## Candidates

| Model | Frozen settings | Ordered candidates |
| --- | --- | --- |
| SVM | `SVC`, `probability=True`, seed 42 | Linear kernel with C 0.01, 0.1, 1, 10; then RBF kernel with C 0.1, 1, 10 and `gamma="scale"` |
| Random forest | 500 trees, `max_features="sqrt"`, seed 42, one worker | `max_depth=20` then unrestricted; `min_samples_leaf=5`, 2, 1 within each depth |

Candidates run in listed order.
Select the highest validation macro F1 for each model.
Break exact ties using the first listed candidate.
Record every candidate, warning, failure, and dependency version.
Do not choose a favorable seed after evaluation.
Persist both selected models and fixed class mapping.
Confirm probability order and model reload equivalence.

## Exploratory evaluation

The existing test labels were opened for the initial comparison.
New test results cannot provide independent confirmation.
After selection, report descriptive test metrics once.
Report macro F1, accuracy, per-class metrics, and confusion matrices.
Use the same test IDs and fixed class order.
Do not tune candidate choices after examining test outcomes.
Do not claim superiority from exploratory differences.
Seek an external cohort for independent confirmation.
