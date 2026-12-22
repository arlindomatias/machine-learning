# Calibration diagnostics for frozen scaffold predictions

Each procedure contributes one out-of-fold prediction per strict development
structure (1,832 rows, 1,473 BBB+). The four ordinary and four class-balanced
logistic regressions use the same outer folds as the 16 nested procedures.
The prior-only baseline and grouped random predictions are not part of this
comparison. Neither model refitting nor probability adjustment occurs here.

## Reading the results

- The [diagram](../plots/reliability.png) compares bin mean predicted probability
  with the fraction labeled BBB+. Below the diagonal means overprediction.
  Inspect [counts](../results/reliability_bins.tsv) before interpreting small bins.
- Expected calibration error (ECE) averages absolute bin gaps, weighted by
  observations. Ten equal-width bins are primary; five and twenty show
  sensitivity. Intervals are left-closed and right-open except the last,
  which includes 1. Empty bins have no mean. Bin choice can change the ranking.
- The joint logistic diagnostic fits `logit(P(Y=1)) = a + b logit(p)`.
  The targets are intercept 0 and slope 1. Slopes below 1 suggest predictions
  are too extreme. Calibration-in-the-large estimates a separate intercept
  with slope fixed at 1; positive values indicate overall underprediction.
- Natural-log loss and logit diagnostics clip probabilities at epsilon
  `1e-15` and its upper counterpart. An exactly wrong 0 or 1 would otherwise
  have infinite log loss. Inspect `n_wrong_extremes` and `n_clipped` alongside
  finite losses. Seven exactly wrong predictions occurred across five
  procedures, including one for RF/FS04. These are prediction events, not
  necessarily distinct structures. The Brier score and reliability bins use
  original probabilities.
- Replacing each probability by its bin mean gives the binned Brier score:
  `reliability - resolution + uncertainty`. The signed binning residual is
  `raw Brier - binned Brier`. Add it back to recover the original score.
  Lower reliability error and greater resolution are desirable. Uncertainty
  reflects class prevalence and is shared by all procedures here.

These pooled diagnostics are descriptive. They do not measure uncertainty
from refitting or establish external calibration. The procedures can select
different calibration methods in different outer folds.

## Reproduce

With the local MLflow server running and the frozen outputs present, from
`BBB_permeability/` run:

```sh
snakemake logs/calibration.run --use-conda --cores 1 --allowed-rules calibration
```

The rule verifies the development manifest, source runs, prediction hashes,
IDs, labels, folds and pooled Brier scores. Only the aggregate tables and
figure are uploaded to the [diagnostic run](http://127.0.0.1:5000/#/experiments/5/runs/39e469cf200e405497c1163a74c22618).
Follow `source_run_id` in the table to inspect each fitted procedure.
