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

### Chemical similarity, confidence and coverage

The median similarity to the nearest training structure was 0.419. All four
procedures had lower Brier scores in the 0.60–1.00 band than in the 0.20–0.30
band. The relationship was not monotonic across all bands. Only 41 structures
had similarity below 0.20.

For SVM / FS05, two filters retained the same number of structures but
different class compositions. Confidence is the probability assigned to
the predicted class. Classification uses the original 0.5 decision threshold.

| Descriptive filter | Retained | BBB− retained | Classification error | Brier |
|---|---:|---:|---:|---:|
| None | 1,832 | 359 | 14.8% | 0.1092 |
| Training similarity ≥ 0.30 | 1,453 | 270 | 13.4% | 0.0998 |
| Confidence ≥ 0.80 | 1,453 | 215 | 9.5% | 0.0816 |

The confidence filter retained 84.0% of BBB+ structures but only 59.9% of
BBB− structures. The lower overall error comes with uneven class coverage.
These comparisons do not establish an abstention threshold.

![Probability error versus coverage](plots/applicability.png)

[Methods](docs/applicability.md) · [Coverage and risk](results/applicability.tsv) ·
[Similarity bands](results/similarity_bands.tsv) ·
[Local MLflow run](http://127.0.0.1:5000/#/experiments/5/runs/ab326eee78c64434ab5f33a01b86c457)

### What does abstention cost?

Across the four procedures, all 100 pooled combinations with both filters
active had higher classification error among rejected than retained predictions.
In 97 combinations, coverage was lower for BBB− than BBB+. These are
overlapping subsets of one development cohort, not independent replications.

For example, requiring similarity ≥ 0.30 and confidence ≥ 0.80 gives:

| Procedure | Retained | BBB− coverage | Error retained | Error rejected |
|---|---:|---:|---:|---:|
| SVM / FS05 | 1,189 | 48.7% | 8.5% | 26.4% |
| Extra Trees / FS04 | 1,021 | 32.3% | 5.8% | 27.1% |
| Random Forest / FS04 | 1,023 | 34.3% | 6.8% | 26.0% |
| Logistic / FS07 | 1,238 | 51.0% | 9.5% | 28.8% |

For SVM, adding this similarity requirement to confidence alone withheld
264 more predictions: 37 errors and 227 correct classifications. Of 359
BBB− structures, 80 were correctly classified, 95 were called BBB+ and
184 received no decision. Specificity among retained rows varied from
17.6% to 73.7% across folds. No rule has been adopted.

[Pooled grid](results/abstention.tsv) · [Fold grid](results/abstention_folds.tsv) ·
[Local MLflow run](http://127.0.0.1:5000/#/experiments/5/runs/611e31eb4eaa4075a24ffb5878dd1ba0)

### Does a lower confidence minimum for negative predictions help?

Holding similarity and the positive prediction minimum fixed, we compared
each lower negative minimum with the corresponding symmetric rule. Of 360
pooled contrasts, 356 recovered additional true negatives, 302 added false
negatives and 346 increased Brier loss among retained predictions. These
comparisons reuse the same structures and change the population evaluated.

At similarity ≥ 0.30 and positive confidence ≥ 0.80, lowering negative
confidence from 0.80 to 0.60 had the following effects:

| Procedure | Additional true negatives | Additional false negatives | BBB− coverage before → after |
|---|---:|---:|---:|
| SVM / FS05 | 11 | 7 | 48.7% → 51.8% |
| Extra Trees / FS04 | 15 | 4 | 32.3% → 36.5% |
| Random Forest / FS04 | 29 | 12 | 34.3% → 42.3% |
| Logistic / FS07 | 25 | 23 | 51.0% → 57.9% |

The rule changes which predictions are reported, not the underlying class
predictions. It cannot correct false positives. No cutoff has been selected.

[Asymmetric results](results/asymmetric.tsv) · [Methods](docs/applicability.md) ·
[Local MLflow run](http://127.0.0.1:5000/#/experiments/5/runs/4c2e98e4fb2041cc93a6c38d2066ee69)

### Development error profiles and linear attribution

The [error profiles](results/error_profiles.tsv) report descriptor quartiles
by confusion cell for each strict procedure. The [linear SHAP table](results/linear_shap.tsv)
explains only logistic FS07. Each of its five training folds was reconstructed
with the original scaling and parameters, reproducing all 1,832 probabilities
exactly. For each validation row, the interventional contribution in log odds
is the coefficient times the difference from the training-fold mean, both
on the model input scale. Adding the training mean logit to the contributions
and applying the sigmoid recovered probabilities within 2.0 × 10⁻¹⁵.

Heavy atom count, hydrogen bond donor count and calculated logP had the
largest mean absolute contributions. These describe this fitted model;
correlated descriptors can share or offset contributions. A hashed Morgan
bit can represent multiple environments and does not identify a unique
substructure. Independent interpretation review is pending.

[Local MLflow run](http://127.0.0.1:5000/#/experiments/5/runs/4449750cc58c4b52845817eeba72e7a9)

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
