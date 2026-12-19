# Matched training-cohort sensitivity

The question is whether adding records with concordant but incomplete
stereochemistry to training changes probability quality **on the same strict
validation structures**. This is not an evaluation on the added chemistry.
The strict development and final holdout manifests were frozen before the
first baseline fit.

## Eligibility audit

The [audit](../results/expansion_qc.tsv) uses identities and structural
representations, not endpoint values. It joins the 2,291 strict and 1,556
expanded-only structures through related forms, nonempty scaffolds and
identical vectors in any of the four feature sets. Links are transitive.
Only additions are blocked. Strict rows retain their original assignments.

| Outer fold | Strict training | Eligible additions | Expanded training | Strict validation |
|---:|---:|---:|---:|---:|
| 0 | 1,465 | 1,136 | 2,601 | 367 |
| 1 | 1,465 | 1,106 | 2,571 | 367 |
| 2 | 1,465 | 1,062 | 2,527 | 367 |
| 3 | 1,467 | 1,032 | 2,499 | 365 |
| 4 | 1,466 | 1,100 | 2,566 | 366 |

Of the 1,556 additions, 432 are eligible in all five folds, 819 in four
and 305 in none. The latter touch the holdout and **include** 107 in one
component bridging holdout and development partitions. Do not subtract
those 107 twice. Shared group IDs in the full audit can reflect paths
through blocked records and are not the original strict partition IDs.

The audit cannot guarantee separation by primary experiment or by every
possible analogue. Among additions, 52 have no Murcko scaffold and 60 had
incomplete tautomer enumeration. These rows still participate in all other
applicable grouping checks. Missing scaffold IDs do not form a shared scaffold.

The [MLflow audit](http://127.0.0.1:5000/#/experiments/3/runs/d376977fa4c84eccbf2328335c3a7c3a)
contains aggregate counts and hashes. The per-fold eligibility and component
tables remain in the local snapshot under `validation/expansion/`.

## Paired comparison

Each strict development structure contributes one out-of-fold probability
per arm and procedure. The strict predictions come from the frozen baseline
and nested runs. In the expanded arm, inner groups are reconstructed from
the actual training rows after exclusions. SVM, Extra Trees and Random Forest
repeat the [nested search](nested_validation.md) with the original seeds.
Changes therefore include the effects of regrouping, tuning and calibration.
Logistic regression retains its fixed C of 1 and fits scaling on each training
fold. All operating characteristics use the descriptive threshold of 0.5.

The [comparison](../results/expansion_comparison.tsv) subtracts strict from
expanded squared error for each validation structure and averages over rows.
Negative differences favor expansion. We resampled 987 strict structural
components within outer folds, keeping predictions paired (5,000 draws,
seed 45). The 95% percentile intervals condition on these predictions and
splits, omit refitting uncertainty and have no multiplicity correction.
All four include zero; this does not establish equivalence.

Independent review reproduced all 24 metric rows and four intervals from
the eight prediction files. After matching inner fold labels across arms,
53–61% of strict training rows changed inner folds. The outer validation
assignments were identical. For SVM and the two tree ensembles, the contrast
therefore measures expansion with renewed model selection, not the effect
of adding records under fixed hyperparameters.

Logistic regression improved in three folds. Its pooled specificity rose
from 41.2% to 43.7%, with sensitivity moving from 94.7% to 94.6%. For SVM,
log loss rose from 0.3566 to 0.3926 despite a small Brier change. The expanded
SVM made two incorrect predictions at exactly 0 or 1, versus none before.
Log loss uses the [calibration convention](calibration.md) of clipping at
1e-15. These observations do not establish a preferred threshold or model.

## Replay from frozen inputs

From the project directory, start [MLflow](tracking.md) and restore the
snapshot, strict predictions, tracking receipts and associated MLflow runs.
Run the audit separately and review its eligibility table before fitting.

```sh
snakemake logs/expansion_audit.run --use-conda --cores 1 \
  --allowed-rules audit_expansion track_expansion_audit
snakemake logs/expansion_comparison.run --use-conda --cores 3 \
  --allowed-rules fit_expansion compare_expansion
```

The [comparison run](http://127.0.0.1:5000/#/experiments/5/runs/483d33a62040459a89695583d52446f2)
stores the paired table and [fold metrics](../results/expansion_metrics.tsv).
Use `expanded_run` in the paired table to locate each parent run. Its five
children report the fold-specific `added_training_rows` and `training_rows`.
