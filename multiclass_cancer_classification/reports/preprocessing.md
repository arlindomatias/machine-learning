# Initial preprocessing verification

Verification date: 2026-12-28.
Frozen split manifest: `../data/split_manifest.json`.
Manifest SHA-256: `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`.

The selector ranked training-set population variances.
Stable ties followed the original feature order.
The selector retained 1,000 named expression features.
StandardScaler fitted those training features only.
No logarithmic transformation was applied.
Validation and test data were transformed without refitting.

| Partition | Samples | Selected features |
| --- | ---: | ---: |
| Training | 560 | 1,000 |
| Validation | 120 | 1,000 |
| Test | 121 | 1,000 |

Altering test expression values did not change selected features.
It also left the fitted scaler means unchanged.
Reloading the saved bundle reproduced all transformed partitions.
No labels or prediction outcomes entered preprocessing.

Local bundle: `../artifacts/preprocessing_2b31dea12a71.joblib`.
Bundle SHA-256: `42a8835640889093dbcc691f63a1d8b1879fcba646e478bc6124601c13c5ca12`.
The generated bundle remains outside Git.
Recreate it from the frozen manifest when needed.
Model training and test evaluation remain pending.

> **Note added 2026-12-28, after the repository audit (DAT-004).** **This document describes
> the first run and two of its statements no longer hold.**
>
> The bundle is now written as `../artifacts/preprocessing.joblib`, with SHA-256
> `d7759b9b3f1cb8986394bddc3164bd9af9ee1baa978f5597b61482ee1465517c`. The digest changed
> because the modules moved from `src.preprocessing` to
> `expression_classification.preprocessing` during the repository standardization and joblib
> stores the class module path. The selected columns, their indices and the scaler statistics
> were verified bit-identical. `../config.yaml` carries the current digest and the reason.
>
> Training and test evaluation are no longer pending: all six models have been trained and
> scored once on the frozen test partition. Nothing else in this document changed, and the
> preprocessing itself was never refitted.
