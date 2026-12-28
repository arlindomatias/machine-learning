# Initial model comparison protocol

Frozen before model training: 2026-12-28.
Primary question: Does the MLP exceed logistic regression?
Primary outcome: MLP macro F1 minus logistic macro F1.

## Inputs and isolation

- Use the frozen `../data/split_manifest.json`.
- Use the fitted training-only preprocessing bundle.
- Verify manifest and preprocessing SHA-256 values before training.
- Verify training and validation IDs against frozen partitions.
- Reject duplicate expression profiles before any new split.
- Use identical transformed features for both models.
- Use the fixed class mapping in `agent_contracts.md`.
- Restrict training and selection to training and validation.
- Never inspect test labels during model development.
- Freeze both models before opening test predictions.
- Never refit using validation or test samples.

## Candidate models

| Model | Frozen settings | Candidate settings |
| --- | --- | --- |
| Logistic regression | L2 penalty, `lbfgs`, `max_iter=2000`, seed 42 | `C`: 0.01, 0.1, 1, 10 |
| MLP | Hidden units 256, 128, 64; ReLU; dropout 0.4, 0.3; five-unit softmax | Adam learning rate: 0.001, 0.0003 |

MLP uses sparse categorical cross-entropy and integer labels.
Its input dimension comes from the transformed training data.
Use batch size 32 and at most 100 epochs.
Early stopping monitors `val_loss`, patience 12.
Restore the best weights and use training seed 42.
Set the random seed before initializing each candidate.
Record library versions, candidate settings, and training history.
Record failed candidates and convergence warnings.

## Selection and reporting

- Select each model using validation macro F1.
- Compute macro F1 across the fixed five-class order.
- Define undefined class metrics as zero.
- Break logistic ties using the smaller `C`.
- Break MLP ties using the first listed learning rate.
- Report every candidate's validation macro F1.
- Do not choose a favorable training seed afterward.
- Reserve multiple-seed stability for a separate protocol.
- Persist selected models and their class mapping.
- Persist the split and preprocessing identifiers.

## Final evaluation

- Compare frozen models once using the same test IDs.
- Report macro F1, accuracy, and per-class metrics.
- Report class counts and labeled confusion matrices.
- Use paired, class-stratified bootstrap resampling.
- Use 2,000 replicates and bootstrap seed 42.
- Resample identical IDs for both model predictions.
- Report the percentile 95% interval for the primary contrast.
- Interpret this interval conditional on the fitted models.
- Do not interpret an inconclusive contrast as equivalence.

## Dependency gate

TensorFlow was initially unavailable in the base environment.
An isolated local environment now provides TensorFlow 2.22.1.
Its full synthetic test suite passed before real training.
Independent leakage review found two integration gaps.
Duplicate-profile rejection and frozen-input checks are being added.
Both checks passed before initial model training.
Frozen-input checks were repeated at 2026-12-28 15:38:00 UTC.
See `initial_training.md` for the release evidence.
