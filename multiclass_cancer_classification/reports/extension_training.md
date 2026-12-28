# SVM and random forest validation

Training date: 2026-12-28.
Protocol: `svm_forest_protocol.md`.
Validation record: `../results/extension_validation.json`.
Validation record SHA-256: `ac0c6c9055013bb8998d22bbf5e5d2a6567c7a321bbc8b384019670e39f20e89`.

The original split and fitted preprocessing bundle were reused.
The frozen-input gate confirmed their recorded SHA-256 values.
Only training and validation samples entered model selection.
All 13 candidates completed successfully.
No candidate warning was reported.

| Model | Candidate | Validation macro F1 |
| --- | --- | ---: |
| SVM | Linear, C 0.01 | 1.000000 |
| SVM | Linear, C 0.1 | 1.000000 |
| SVM | Linear, C 1 | 1.000000 |
| SVM | Linear, C 10 | 1.000000 |
| SVM | RBF, C 0.1 | 0.979804 |
| SVM | RBF, C 1 | 0.990698 |
| SVM | RBF, C 10 | 0.990698 |
| Random forest | Depth 20, leaf 5 | 1.000000 |
| Random forest | Depth 20, leaf 2 | 1.000000 |
| Random forest | Depth 20, leaf 1 | 1.000000 |
| Random forest | Unlimited depth, leaf 5 | 1.000000 |
| Random forest | Unlimited depth, leaf 2 | 1.000000 |
| Random forest | Unlimited depth, leaf 1 | 1.000000 |

The frozen tie rule selected linear SVM with C 0.01.
It selected 500 forest trees, depth 20, and leaf 5.
Both selected models were persisted outside Git.
Reloaded validation probabilities matched within tolerance 1e-6.

| Model | Local artifact | Model SHA-256 |
| --- | --- | --- |
| SVM | `../artifacts/extension_2b31dea12a71/svm/model.joblib` | `68908acb459a105077d2fc8e8be841cb82bb0c17ecdcfaa21942ab42852c8be6` |
| Random forest | `../artifacts/extension_2b31dea12a71/forest/model.joblib` | `03a883d0917bf1e784da2b2e07b1530d6abddbe91c3deac94e3aab23b0582d00` |

The original test set was already consulted.
Any extension test comparison remains exploratory.
Independent configuration review precedes its evaluation.
