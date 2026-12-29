# Initial tumor classification comparison

Evaluation date: 2026-12-28.
Protocol: `initial_comparison_protocol.md`.
Training record: `initial_training.md`.
Machine-readable results: `../results/initial_test_metrics.json`.
Result SHA-256: `a7049462d9ae6f4ae4522c4950740220505ede48247d73784ed2cc942fc3b038`.

## Findings

- Both models classified most held-out tumor samples correctly.
- The MLP exceeded logistic macro F1 by 0.006801.
- The 95% bootstrap interval includes no difference.

| Model | Test samples | Macro F1 | Accuracy |
| --- | ---: | ---: | ---: |
| Logistic regression | 121 | 0.986123 | 0.983471 |
| MLP | 121 | 0.992924 | 0.991736 |

The primary contrast is MLP minus logistic macro F1.
Its observed value is 0.006801186679851967.
The paired, class-stratified bootstrap interval spans 0 to 0.02108575924468925.
This interval uses 2,000 replicates and seed 42.
It conditions on these fitted models and this test set.
It does not quantify training-seed variability.
These data do not establish clear superiority or equivalence.

## Class-level performance

| Class | Support | Logistic precision | Logistic recall | Logistic F1 | MLP precision | MLP recall | MLP F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRCA | 45 | 0.957447 | 1.000000 | 0.978261 | 0.978261 | 1.000000 | 0.989011 |
| COAD | 12 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| KIRC | 22 | 1.000000 | 0.954545 | 0.976744 | 1.000000 | 1.000000 | 1.000000 |
| LUAD | 21 | 1.000000 | 0.952381 | 0.975610 | 1.000000 | 0.952381 | 0.975610 |
| PRAD | 21 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |

Undefined class precision or F1 would be zero.
No undefined class metric occurred in this evaluation.
Logistic regression misclassified two samples as BRCA.
The MLP misclassified one LUAD sample as BRCA.
See the labeled confusion matrices:
[logistic regression](../plots/logistic_confusion.png) and
[MLP](../plots/mlp_confusion.png).

## Reproducibility and limits

The frozen split contains 560 training samples.
It also contains 120 validation and 121 test samples.
Feature selection and standardization used training samples only.
All four logistic candidates achieved validation macro F1 1.0.
Both MLP candidates achieved validation macro F1 1.0.
Frozen tie rules selected C 0.01 and learning rate 0.001.
Models and preprocessing were reloaded successfully.
The release gate checked frozen artifact hashes and sample IDs.

The test set contains only 12 COAD samples.
One split cannot establish stability across alternative partitions.
No external cohort or training-seed stability analysis occurred.
The source archive checksum and download date remain unknown.
This tumor-only dataset cannot validate clinical screening.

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
