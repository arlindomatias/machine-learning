# Exploratory SVM and forest comparison

Evaluation date: 2026-12-28.
Protocol: `svm_forest_protocol.md`.
Validation: `extension_training.md`.
Machine-readable results: `../results/extension_test_metrics.json`.
Result SHA-256: `74d13af429c7619d95d3519d4e44f6ff3294364d2dd4704e78ec528e1770b4ac`.

## Findings

- The frozen SVM matched logistic regression's test results.
- The random forest scored below both initial models.
- These differences are exploratory, not confirmatory.

| Model | Test samples | Macro F1 | Accuracy |
| --- | ---: | ---: | ---: |
| MLP | 121 | 0.992924 | 0.991736 |
| Logistic regression | 121 | 0.986123 | 0.983471 |
| Linear SVM | 121 | 0.986123 | 0.983471 |
| Random forest | 121 | 0.978897 | 0.975207 |

The initial models' values come from `initial_comparison.md`.
All four models share the original frozen test samples.
No extension configuration changed after test evaluation.

## Extension class metrics

| Class | Support | SVM precision | SVM recall | SVM F1 | Forest precision | Forest recall | Forest F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRCA | 45 | 0.957447 | 1.000000 | 0.978261 | 0.937500 | 1.000000 | 0.967742 |
| COAD | 12 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |
| KIRC | 22 | 1.000000 | 0.954545 | 0.976744 | 1.000000 | 0.954545 | 0.976744 |
| LUAD | 21 | 1.000000 | 0.952381 | 0.975610 | 1.000000 | 0.904762 | 0.950000 |
| PRAD | 21 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |

Undefined precision or F1 would be reported as zero.
No undefined class metric occurred here.
The SVM misclassified one KIRC and one LUAD.
The forest misclassified one KIRC and two LUAD.
Every misclassification was predicted as BRCA.
See [SVM confusion](../plots/svm_confusion.png) and
[forest confusion](../plots/forest_confusion.png).

## Limitations

The same test set informed the earlier initial comparison.
These extension outcomes cannot validate model superiority.
The small COAD test count limits class-specific precision.
Training used one seed and one frozen partition.
No external cohort was evaluated.
Tumor-only classification cannot establish clinical screening performance.
