# Chemical similarity and prediction confidence

For each strict development structure, compare its chiral radius-2 Morgan
fingerprint (FS05, 2,048 bits) with the structures in its four training
folds. The score is the largest Tanimoto similarity: the number of shared
on-bits divided by the number present in either fingerprint. The validation
fold contributes no neighbors. The same chemical similarity is used for all
four procedures, including those trained on other feature sets.

Confidence is the probability assigned to the predicted class,
`max(p, 1 − p)`, where `p` is the frozen out-of-fold BBB+ probability.
It measures how decisive the prediction is. Even a value of 1 can be wrong.

## Reading the tables

- `similarity_bands.tsv` uses disjoint intervals, including the lower
  endpoint and excluding the upper one. Compare error within each band
  alongside its sample size, class counts and fold support.
- `applicability.tsv` applies one minimum at a time, retaining scores at or
  above it. Coverage is the fraction of all development structures retained.
  Each row reports probability error (Brier) and classification performance
  at 0.5 on those structures. Undefined metrics are blank. Confidence filters
  can retain different structures for each procedure.

These descriptive curves change the evaluated population. A lower Brier
score can reflect a different class mix or the exclusion of difficult
chemistry. Check how many BBB− examples remain before interpreting a low
overall error. No minimum defines an operational applicability boundary.

## Independent checks

Independent review reproduced 96 coverage rows and 24 band rows using
1,342,488 cross-fold pairs. Reading probabilities with round-trip precision
did not change any cutoff membership or classification. At similarity ≥ 0.80,
all 24 retained structures were BBB+, so specificity was undefined. At
confidence 1, Random Forest made one false positive among 101 predictions.

## Replay

Restore the local snapshot, strict predictions and MLflow database. Start
the [tracking server](tracking.md) and run from `BBB_permeability/`:

```sh
snakemake logs/applicability.run --use-conda --cores 1 --allowed-rules applicability
```

The rule checks the development and fingerprint digests, then verifies the
prediction hashes against the reviewed calibration table. The MLflow run
links the source run IDs and stores the two aggregate tables and plot.

## Joint abstention diagnostics

The [grid](../config/abstention.yaml) crosses six similarity minima with six
confidence minima. A prediction is retained only if it meets **both** minima,
including equality. Similarity 0 disables the chemical filter; confidence
0.5 disables the confidence filter. Neither filter uses the true label.

- `positive_coverage` and `negative_coverage` divide retained counts by all
  observed examples of the respective class, including rejected examples.
- `tp`, `tn`, `fp`, `fn`, sensitivity and specificity describe retained
  predictions only. To count missed BBB− structures across the full population,
  distinguish false positives from rejected negatives.
- Rejected error and Brier use the original predictions that would have been
  withheld. They measure whether a filter concentrates errors among rejected
  rows. They are undefined when all rows are retained.

The pooled estimates weight structures equally. Fold rows show how much the
same filter varies across structural partitions. The grid is exploratory:
the procedures, cutoffs and observations overlap, and choosing the most
favorable cell would give an optimistic performance estimate.

After restoring the reviewed applicability run, execute separately:

```sh
snakemake logs/abstention.run --use-conda --cores 1 --allowed-rules abstention
```

## Separate confidence minima for predicted classes

For a frozen probability `p`, retain a structure only if it meets the
similarity minimum and passes the applicable confidence check:

- `p >= 0.5`: require `p >= min_positive_confidence`.
- `p < 0.5`: require `1 - p >= min_negative_confidence`.

Changing the minimum for predicted negatives can only change true negatives
and false negatives among accepted predictions. It cannot recover a BBB−
example predicted as BBB+. The observed label enters only after filtering.
The proportion of accepted negative predictions that are correct is
`tn / (tn + fn)`, distinct from specificity `tn / (tn + fp)` and from
negative coverage `(tn + fp) / (tn + fp + rejected_negative)`.

The [pooled grid](../results/asymmetric.tsv) includes equal-minimum controls.
Each control is compared with the corresponding symmetric result, both
pooled and within each fold. The two predicted classes' confusion counts
are also checked separately throughout the grid. Fold results are stored
in `cache/asymmetric_folds.tsv` and as a local MLflow artifact.

Independent review reproduced all 864 pooled and 4,320 fold rows, including
864 symmetric controls across both tables. Both predictions tied at 0.5
used the positive minimum. In all 720 pooled unequal-minimum combinations,
rejected predictions had higher error and Brier loss than accepted ones.
In 676 of those combinations, BBB− coverage was lower than BBB+ coverage.
These results describe the frozen development predictions only.

```sh
snakemake logs/asymmetric.run --use-conda --cores 1 --allowed-rules asymmetric
```
