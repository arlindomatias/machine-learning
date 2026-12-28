# Exploratory dimensionality reduction comparison

Evaluation date: 2026-12-28.
Protocol: `reduction_protocol.md`.
Training: `reduction_training.md`.
Release checks: `reduction_release_checks.md`.
Machine-readable results: `../results/reduction_test_metrics.json`.
Result SHA-256: `5d4355207566f9b84624eb6b9bd58e58f02a25fbd7bcc07ce7238ea7b387f9f2`.

## Findings

- PCA matched the earlier unreduced logistic test metrics.
- The autoencoder pipeline scored below the PCA pipeline.
- The previously opened test limits interpretation to exploration.

| Pipeline | Features | Test samples | Macro F1 | Accuracy |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression without reduction | 1,000 | 121 | 0.986123 | 0.983471 |
| PCA then logistic regression | 50 | 121 | 0.986123 | 0.983471 |
| Autoencoder then logistic regression | 50 | 121 | 0.972782 | 0.975207 |

The unreduced values come from `initial_comparison.md`.
Both reductions used the same frozen training partition.
Both classifiers selected C 0.01 by validation ties.
Each reduction had its own training-fitted output scaler.
No model was revised after seeing these outcomes.

## Class-level performance

| Class | Support | PCA precision | PCA recall | PCA F1 | Autoencoder precision | Autoencoder recall | Autoencoder F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BRCA | 45 | 0.957447 | 1.000000 | 0.978261 | 0.957447 | 1.000000 | 0.978261 |
| COAD | 12 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0.916667 | 0.956522 |
| KIRC | 22 | 1.000000 | 0.954545 | 0.976744 | 1.000000 | 0.954545 | 0.976744 |
| LUAD | 21 | 1.000000 | 0.952381 | 0.975610 | 0.952381 | 0.952381 | 0.952381 |
| PRAD | 21 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 1.000000 |

PCA misclassified one KIRC and one LUAD.
The autoencoder misclassified one COAD, KIRC, and LUAD.
See [PCA confusion](../plots/pca_confusion.png) and
[autoencoder confusion](../plots/autoencoder_confusion.png).

## Limitations

Only one frozen partition and one autoencoder seed were evaluated.
The test set contains 12 COAD samples.
The autoencoder outcome depends on its fixed architecture.
This comparison cannot establish general reduction superiority.
No external cohort supports independent confirmation.
Tumor-only classification cannot validate clinical screening.
