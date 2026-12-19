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
