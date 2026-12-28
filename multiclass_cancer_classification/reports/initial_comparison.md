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
