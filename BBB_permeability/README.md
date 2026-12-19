# Blood–brain barrier permeability

This project studies how molecular structure predicts the published B3DB
BBB+/BBB− classification. PubChem provides an independent check on the
recorded structure, not on the experimental label. A benchmark probability
does not directly measure human brain exposure. Transport mechanisms are
separate future targets, conditional on adequate experimental evidence.

## First results: selection during identity matching

The pinned [B3DB](https://github.com/theochem/B3DB) classification file
contained 7,807 records. The initial linkage retained 3,687, quarantined
4,069 and reserved 51 group D records for conflict review. The 3,687 matches
include 1,395 group C records reserved for transfer analysis.

| Primary groups A+B, before downstream exclusions | Published | Matched | Retained |
|---|---:|---:|---:|
| BBB+ | 3,416 | 1,842 | 53.92% |
| BBB− | 1,263 | 450 | 35.63% |

The difference matters: BBB+ prevalence rose from 73.0% to 80.4%. Missing
identifier matches contributed more to this gap than unspecified stereo,
even though stereo accounted for more quarantines. See the
[selection audit](docs/selection_audit.md) and [aggregate results](results/).
These are **curation results**, not model performance.

The [approved downstream analysis](docs/decisions.md) separates a strict
cohort from a sensitivity cohort with concordant but incomplete stereo.
Record 3926 is quarantined in both because its name conflicts with its structure.
The phase 2 counts above describe the frozen snapshot before this decision.

## Molecular features

The [derived cohorts](docs/features.md) contain 2,291 strict A+B structures
and 3,847 expanded A+B structures **including the strict cohort**. The 1,395
matched C structures are reserved for internal transfer. All four matrices
share a 5,242-row index. Use the membership table to select the intended
population; never treat the entire matrix as a training set.

| Representation | Columns | Distinct vectors |
|---|---:|---:|
| FS01 — physicochemical descriptors | 12 | 3,229 |
| FS04 — MACCS keys | 167 | 3,086 |
| FS05 — chiral Morgan, radius 2 | 2,048 | 5,165 |
| FS07 — FS01 plus FS05 | 2,060 | 5,177 |

Different structures can have identical features. The [QC table](results/feature_qc.tsv)
and [MLflow walkthrough](docs/feature_tracking.md) document the representations.

## Development baselines

Five-fold scaffold-grouped cross-validation used 1,832 strict-cohort
structures. The 459-structure final holdout remains unevaluated. These
are pooled out-of-fold results for BBB+ at a threshold of 0.5.

| Baseline | Brier ↓ | ROC-AUC | Average precision | Sensitivity | Specificity |
|---|---:|---:|---:|---:|---:|
| Training-fold prevalence | 0.1576 | 0.499 | 0.804 | 100.0% | 0.0% |
| Logistic, FS01 | 0.1248 | 0.784 | 0.928 | 97.1% | 26.5% |
| Logistic, FS04 | 0.1260 | 0.803 | 0.938 | 94.0% | 36.5% |
| Logistic, FS05 | 0.1250 | 0.812 | 0.938 | 95.0% | 37.3% |
| Logistic, FS07 | 0.1213 | 0.829 | 0.947 | 94.7% | 41.2% |
| Class-balanced logistic, FS07 | 0.1272 | 0.828 | 0.946 | 91.0% | 50.7% |

FS07 logistic regression had the lowest observed Brier score. Class weighting
correctly identified 34 additional negatives at the cost of 55 more missed
positives. These are descriptive comparisons, not a final model choice.
The grouped random design gave a lower Brier score (0.1115) for FS07 logistic
regression. Neither design establishes independence by study.

See [validation](docs/validation.md), [fold and pooled metrics](results/baseline_metrics.tsv),
[run IDs](results/baseline_summary.tsv), [scaffold plots](plots/baseline_scaffold.png)
and [grouped random plots](plots/baseline_random.png). In the local
[MLflow experiment](http://127.0.0.1:5000/#/experiments/5), expand a parent
run to inspect its five validation folds. The [comparison run](http://127.0.0.1:5000/#/experiments/5/runs/5ef26d2706a34ef0a7dc12cc219f8005)
contains aggregate plots and tables only.

### Phase 5: uncertainty in the baseline comparison

The [paired Brier differences](results/paired_brier.tsv) subtract the FS07
logistic score from each candidate score. Positive differences favor FS07.
The workflow resamples 987 structural components within their original folds
5,000 times using paired draws across models and structure-weighted scores.
The 95% percentile intervals include zero for ordinary FS01 and FS04, and
only narrowly exclude zero for FS05. These exploratory intervals condition
on fixed development predictions, omit refitting uncertainty and do not
adjust for multiple comparisons or post hoc choice of the reference.
They do not establish a definitive winner.

For an isolated replay from the frozen development predictions, run:

```sh
snakemake logs/paired_brier.run --use-conda --cores 1 --forcerun paired_brier \
  --allowed-rules paired_brier track_uncertainty
```

This allows only the bootstrap and its tracking rule. Restore missing local
inputs rather than regenerating folds or predictions. The [digest manifest](config/frozen_baselines.yaml)
binds the development assignments, row index, four matrices and nine prediction
files to their original roles. A replay must reproduce the committed TSV.

### Nested algorithm comparison

The [nested protocol](docs/nested_validation.md) evaluated 16 combinations
of classifier and representation with grouped hyperparameter and calibration
search. The 1,832 development structures and five outer folds are unchanged.

| Procedure | Brier ↓ | ROC-AUC | Sensitivity | Specificity |
|---|---:|---:|---:|---:|
| Logistic regression, FS07 (reference) | 0.1213 | 0.829 | 94.7% | 41.2% |
| SVM, FS05 | 0.1092 | 0.829 | 97.9% | 33.1% |
| Extra Trees, FS04 | 0.1094 | 0.848 | 98.2% | 29.8% |
| Random Forest, FS07 | 0.1105 | 0.830 | 98.2% | 31.5% |
| XGBoost, FS07 | 0.1175 | 0.820 | 97.7% | 26.5% |

Each new algorithm is shown with its lowest observed pooled Brier score.
At threshold 0.5, none of the 16 candidates matched the reference specificity.
The 0.0002 difference between the first two Brier scores is descriptive;
the intervals compare each candidate with the reference, not with one another.
No final model was selected or evaluated on the holdout.

![Paired Brier differences and operating characteristics](plots/nested_comparison.png)

[All candidates](results/nested_comparison.tsv) · [Fold metrics](results/nested_metrics.tsv) ·
[Local MLflow comparison](http://127.0.0.1:5000/#/experiments/5/runs/9e7b4902bc344632ab2bd91cd944b4bc)

### Calibration of the 24 frozen procedures

The lowest observed Brier score (SVM/FS05, 0.1092), log loss (Extra Trees/FS04,
0.3508) and ten-bin expected calibration error (Random Forest/FS04, 0.0099)
belong to different procedures. ECE depends on binning: with 20 bins the
lowest value was 0.0186 for logistic FS01, versus 0.0274 for RF/FS04.
These diagnostics do not select a final model or change its probabilities.

For example, in the 0.80–0.90 prediction bin of RF/FS04, the mean prediction
was 85.6% and 325 of 386 structures (84.2%) carried a BBB+ label. This
describes agreement with the benchmark, not a human brain exposure rate.

[Reliability diagrams](plots/reliability.png) · [Diagnostic table](results/calibration.tsv) ·
[Bin counts](results/reliability_bins.tsv) · [Methods](docs/calibration.md)

### Does expanding the training cohort help?

Adding 1,032–1,136 eligible structures per training fold lowered the observed
Brier score only for logistic regression. All four paired 95% intervals
included zero. The evaluation used the same 1,832 strict development
structures in both arms. Performance on the additions themselves is unknown.

| Procedure | Strict Brier | Expanded Brier | Expanded − strict (95% interval) |
|---|---:|---:|---:|
| SVM / FS05 | 0.10920 | 0.10970 | +0.00050 (−0.00167, +0.00258) |
| Extra Trees / FS04 | 0.10939 | 0.10984 | +0.00044 (−0.00326, +0.00426) |
| Random Forest / FS04 | 0.11084 | 0.11178 | +0.00094 (−0.00278, +0.00472) |
| Logistic / FS07 | 0.12131 | 0.11836 | −0.00294 (−0.00919, +0.00262) |

[Eligibility and methods](docs/expansion.md) · [Paired results](results/expansion_comparison.tsv) ·
[Expanded fold metrics](results/expansion_metrics.tsv)

## Reproduction

Work from `BBB_permeability/` with Snakemake 9, Conda, and `DATA` pointing
to the local dataset root. Follow the [snapshot instructions](docs/linkage.md)
and start the [local MLflow server](docs/tracking.md) first. Git contains
aggregate results and manifests, not the raw responses, row-level exports
or local tracking database.

```sh
snakemake -n --use-conda --cores 1
snakemake --use-conda --cores 1
```

Inspect [dataset tracking](docs/dataset_tracking.md) to compare inputs by
digest. Review the [source audit](docs/source_audit.md) for release details,
reuse terms, and the distinction between the base file and later additions.
