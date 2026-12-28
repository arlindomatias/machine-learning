# Initial training and validation

Training date: 2026-12-28.
Protocol: `initial_comparison_protocol.md`.
Split manifest SHA-256: `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`.
Preprocessing bundle SHA-256: `42a8835640889093dbcc691f63a1d8b1879fcba646e478bc6124601c13c5ca12`.
Validation record: `../results/initial_validation.json`.
Validation record SHA-256: `ee24d1a45b63c7e61b5874830488c07d35e2bbda7f7d239cc1791c519ea838b3`.

Both searches used identical transformed training and validation features.
The frozen-input gate verified sample IDs and artifact checksums.
Neither search received test samples or test outcomes.
All six candidates completed without recorded convergence warnings.
The gate was rechecked at 2026-12-28 15:38:00 UTC.
Command: `verify_frozen_inputs(train, validation, manifest_path, bundle_path, expected_manifest_sha256=record["manifest_sha256"], expected_preprocessing_sha256=record["preprocessing_sha256"])`.
Verified shapes were 560 by 1,000 and 120 by 1,000.
Both returned SHA-256 values matched those recorded above.

| Model | Candidate | Validation macro F1 |
| --- | --- | ---: |
| Logistic regression | C = 0.01 | 1.0 |
| Logistic regression | C = 0.1 | 1.0 |
| Logistic regression | C = 1 | 1.0 |
| Logistic regression | C = 10 | 1.0 |
| MLP | Learning rate = 0.001 | 1.0 |
| MLP | Learning rate = 0.0003 | 1.0 |

The frozen tie rules selected C = 0.01.
They also selected MLP learning rate = 0.001.
Both fitted models were persisted outside Git.
Reloaded validation probabilities matched within absolute tolerance 1e-6.

| Model | Local artifact | Model SHA-256 |
| --- | --- | --- |
| Logistic regression | `../artifacts/initial_2b31dea12a71/logistic/model.joblib` | `1aa65704e128085236c53f7a0df2a0f44a4d846a1d12656ecc5e9b5422f53476` |
| MLP | `../artifacts/initial_2b31dea12a71/mlp/model.keras` | `7425b8a63f6587041d431452737653486fa4b3c4426cfb2e9886b2577d7606a0` |

Python 3.13.9, NumPy 2.3.5, and pandas 2.3.3 were used.
Scikit-learn 1.7.2 and TensorFlow 2.22.1 were used.
The MLP used Keras 3.16.0.
Complete candidate histories and versions accompany model artifacts.
The local environment used system packages plus isolated TensorFlow.

Validation perfection cannot establish external generalization.
Independent review confirmed the candidate grids and model hashes.
Its initial release check requested a timestamped gate record.
The gate record is now present.
The orchestrator released final test evaluation after recheck.
The reviewed configurations remain frozen.
