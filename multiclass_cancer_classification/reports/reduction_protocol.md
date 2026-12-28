# PCA and autoencoder exploratory protocol

Recorded: 2026-12-28.
Status: frozen before dimensionality-reduction training.
Question: How do two training-only reductions compare?

## Common inputs

- Reuse the frozen training, validation, and test sample IDs.
- Verify manifest and preprocessing bundle SHA-256 values.
- Use identical standardized 1,000-feature inputs.
- Fit both reducers using training samples only.
- Output exactly 50 continuous features per sample.
- Standardize each reducer's output using training samples only.
- Preserve sample IDs and fixed five-class encoding.
- Use a logistic classifier after either reduction.
- Never fit a reducer using validation or test samples.

Manifest SHA-256: `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`.
Preprocessing SHA-256: `42a8835640889093dbcc691f63a1d8b1879fcba646e478bc6124601c13c5ca12`.

## Reducers

| Reducer | Frozen configuration |
| --- | --- |
| PCA | 50 components, `svd_solver="full"`, seed 42 |
| Autoencoder | Dense encoder 256, 128, 50; decoder 128, 256, 1,000 |

The autoencoder uses ReLU hidden activations.
The bottleneck and reconstruction outputs use linear activations.
Optimize mean squared reconstruction error using Adam.
Use learning rate 0.001, batch size 32, seed 42.
Cap preliminary training at 100 epochs.
Reserve 10% of training IDs for internal reconstruction validation.
Stratify this internal partition using training labels.
Use internal seed 42 and restore best weights.
Monitor internal `val_loss` with patience 12.
Set final epoch count to the best preliminary epoch.
Reset seed 42 and refit on all training samples.
Never use outer validation for reconstruction stopping.
Persist the fitted PCA and final autoencoder encoder.
Record internal IDs and selected final epoch count.

## Downstream classifier

| Classifier | Frozen candidates |
| --- | --- |
| Logistic regression | L2, `lbfgs`, `max_iter=2000`, C 0.01, 0.1, 1, 10 |

For each reducer, fit `StandardScaler` on reduced training features.
Transform reduced training, outer validation, and test features.
Train each classifier on its own scaled training features.
Select using scaled outer validation features.
Persist each fitted reduced-space scaler.
Choose C using outer validation macro F1.
Break exact ties using the first listed C.
Record every candidate, warning, and failure.
Persist selected models and their feature names.
Check probabilities and reload equivalence.

## Evaluation limits

The original test set was previously opened.
Evaluate frozen pipelines descriptively on those same IDs.
Report macro F1, accuracy, class metrics, and confusion matrices.
Do not use exploratory outcomes for further tuning.
Do not claim independent superiority from this comparison.
An external cohort remains necessary for confirmation.

## Pre-training clarification

Reduced feature scales may differ between PCA and autoencoder.
The reduced-space scalers prevent an unfair regularization comparison.
This clarification preceded any real reduction training.
