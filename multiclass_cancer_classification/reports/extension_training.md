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
