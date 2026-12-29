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

> **Note added 2026-12-28, after the repository audit (REP-001).** **This document describes
> the first run.** It is kept as the dated record of that run and is not rewritten. Three
> things in it no longer resolve:
>
> * The machine-readable records moved from `../results/*.json` to `*.json` in this folder,
>   when the repository was standardized. `../results/` now holds `.tsv` tables only.
> * The artifact paths `../artifacts/<stage>_2b31dea12a71/...` no longer exist. The artifacts
>   are written to `../artifacts/<stage>/`.
> * Every SHA-256 quoted below for a record or a model belongs to that first run and matches
>   no current file. The current digests are not quoted here on purpose: a run record carries
>   its own timestamp, so its digest changes on every rerun even when every number in it is
>   identical. Read them from the JSON files themselves.
>
> The frozen split manifest `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`
> is unchanged. The preprocessing bundle is now
> `d7759b9b3f1cb8986394bddc3164bd9af9ee1baa978f5597b61482ee1465517c`, for the reason given in
> `preprocessing.md`; its contents were verified bit-identical.
>
> The autoencoder stopped at **31** epochs, not the 36 recorded here. Its fit was not
> deterministic when this document was written; the cause was the size of the TensorFlow
> thread pools and it has since been pinned to one thread. See `reduction_comparison.md`.
