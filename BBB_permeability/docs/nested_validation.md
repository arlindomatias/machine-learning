# Nested model comparison on the strict development cohort

The unit of comparison is an algorithm **with its tuning and calibration
procedure**, not a single hyperparameter setting. The outer evaluation uses
the same 1,832 structures and scaffold assignments as the baseline. No
holdout, transfer or expanded-only observations enter tuning or scoring.

## What happens in each outer fold

1. Verify the [frozen hashes](../config/frozen_baselines.yaml) of the
   development manifest, row index and four matrices. Reconstruct the union
   of structural groups and equal vectors and check that no group spans
   outer folds.
2. Set aside the outer validation rows. On the remaining groups, construct
   three stratified inner folds shared across algorithms and representations.
   The random seed is the configured seed plus the outer fold number.
3. Draw three hyperparameter sets from the [fixed search space](../config/nested.yaml).
   Compare each draw with each supported calibration method. Tree models
   can also return uncalibrated probabilities. The RBF SVM uses only grouped
   calibration of its decision scores, not the internal libsvm probability fit.
4. Within each inner training partition, obtain calibration scores by another
   three-way grouped split. Scaling of continuous descriptors belongs to the
   estimator pipeline. Isotonic regression requires at least 800 pooled
   calibration scores and 40 rows of each class in every relevant training
   partition. These are operational support checks, not evidence of calibration.
5. Minimize mean inner-fold Brier loss, refit the chosen procedure on the
   outer training rows and predict the outer validation rows once. Calibration
   during refitting again uses grouped out-of-fold scores. Repeat for all five
   outer folds.

The pooled outer Brier score weights each development structure equally.
Confusion counts use 0.5. The paired bootstrap uses the same development
groups and reference predictions as the [baseline comparison](../README.md).
Positive differences favor the logistic FS07 reference. Intervals are
exploratory and conditional on these predictions. Searching across many
procedures can bias the apparent performance of the best observed one.

## Inspect an experiment

In the local [classification experiment](http://127.0.0.1:5000/#/experiments/5),
open the [RF/FS01 pilot](http://127.0.0.1:5000/#/experiments/5/runs/2569f790e1eb4c50ba3b7d1f4aa4621a).
The parent contains `search_space.json` and pooled outer metrics. Each
child contains `inner_search.json`, the selected parameters, `inner_brier`
and the separate outer `brier_score`. The latter evaluates a prediction on
structures unseen during that search. Neither score is a final test result.
Row-level predictions remain local.

## Reproduce from the frozen local inputs

From the project directory, start the [tracking server](tracking.md) and
activate `genomic-variants`. Use the restricted rule list to prevent a missing
input from triggering upstream training or split generation.

```sh
snakemake logs/nested_comparison.run -n --use-conda --cores 4 \
  --allowed-rules evaluate_nested compare_nested
snakemake logs/nested_comparison.run --use-conda --cores 4 \
  --allowed-rules evaluate_nested compare_nested
```

The first run creates the isolated [CPU environment](../envs/bbb-comparison.yaml).
Parallelism is across candidate jobs. Each estimator and search uses one thread.
The comparison rule verifies prediction digests against MLflow and recomputes
fold and pooled losses before writing the aggregate comparison.
