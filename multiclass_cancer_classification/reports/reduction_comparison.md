# Exploratory dimensionality reduction comparison

Evaluation date: 2026-12-28.
Protocol: `reduction_protocol.md`.
Training: `reduction_training.md`.
Release checks: `reduction_release_checks.md`.
Machine-readable results: `../results/reduction_test_metrics.json`.
Result SHA-256: `5d4355207566f9b84624eb6b9bd58e58f02a25fbd7bcc07ce7238ea7b387f9f2`.

> **Note added 2026-12-28, after the repository audit (SCI-204, COD-203).** When this comparison
> was released the autoencoder value was **one draw of a fit that was not deterministic**. Three
> runs on 2026-12-28 stopped at epochs 36, 34 and 31 and gave test macro F1 0.9728, 0.9861 and
> 0.9728. The error that moves is always the same COAD sample predicted as LUAD, and the swing
> spans the whole gap to PCA. Read "scored below PCA" below as one run out of three, not as a
> property of the method.
>
> **Resolved the same day.** The cause was the size of the TensorFlow thread pools: a different
> pool size changes the order in which partial sums are added, and floating-point addition is
> not associative. Both pools are now pinned to one thread, op determinism is enabled and the
> thread count is recorded in `reduction_validation.json`. Retrained under 8 CPUs and again
> under 2, the fit returns epoch 31 both times, with identical reconstruction losses and a
> bit-identical reduced-space scaler. The numbers in the tables are unchanged and are the
> released ones; they are now reproducible rather than one of three outcomes.
>
> **Note added 2026-12-28 (REP-001).** The header above describes the first run. The
> machine-readable record moved from `../results/reduction_test_metrics.json` to
> `reduction_test_metrics.json` in this folder, and the result SHA-256 quoted there belongs to
> that run. A run record carries its own timestamp, so its digest changes on every rerun even
> when every number in it is identical; read the current one from the file.

## Findings

- PCA matched the earlier unreduced logistic test metrics.
- ~~The autoencoder pipeline scored below the PCA pipeline.~~ In this run the autoencoder
  pipeline scored below the PCA pipeline, by one test sample of 121. In another of the three
  recorded runs the two were equal. The two reductions cannot be ordered on this test set.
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
