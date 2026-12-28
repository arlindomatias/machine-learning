# PCA and autoencoder validation

Training date: 2026-12-28.
Protocol: `reduction_protocol.md`.
Validation record: `../results/reduction_validation.json`.
Validation record SHA-256: `653a2aeef6ce9cb421d18d1d68a2f54d78472b5a602fb4816db038be978f18cd`.

Both reducers received the same 560 training samples.
Both used the same 1,000 standardized expression features.
Each reducer emitted 50 features per sample.
Each reduced-space scaler fitted training samples only.
No reducer or scaler fitted outer validation samples.
Neither pipeline used test results for selection.

The PCA used full SVD with 50 components.
The autoencoder reserved 56 training samples internally.
Its internal training subset contained 504 samples.
Internal reconstruction loss selected 36 final epochs.
The final autoencoder refitted on all 560 training samples.

| Reducer | Logistic C | Validation macro F1 |
| --- | ---: | ---: |
| PCA | 0.01 | 1.0 |
| PCA | 0.1 | 1.0 |
| PCA | 1 | 1.0 |
| PCA | 10 | 1.0 |
| Autoencoder | 0.01 | 1.0 |
| Autoencoder | 0.1 | 1.0 |
| Autoencoder | 1 | 1.0 |
| Autoencoder | 10 | 1.0 |

Frozen tie rules selected C 0.01 for both classifiers.
All eight classifier candidates completed successfully.
Reloaded reducers and classifiers reproduced validation outputs.
Reducers, scalers, and classifiers remain outside Git.
Their complete checksums appear in the validation record.
Any test evaluation will be descriptive and exploratory.
See `reduction_release_checks.md` for independent pre-test checks.
