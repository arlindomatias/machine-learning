# Phase 4 — Split feasibility and manifests

The [approved protocol](decisions.md#2026-12-18--phase-4-baseline-protocol)
is feasible on the frozen strict A+B cohort. The final holdout has **459 of
2,291 structures (20.03%)**. Both five-fold CV designs use the same 1,832
development structures. This step generates assignments and aggregate QC only.

## Cohort, grouping and allocation

- Select strict, matched A/B evidence using `cohort_membership.tsv`. Join
  its structure IDs to the `strict_primary` labels and frozen feature index by
  `structure_id`. The index's zero-based `row_index` is a matrix offset. Check
  the index and four arrays against phase 3 QC hashes. Source record 3926
  remains quarantined; C and expanded-only structures are excluded.
- Build connected components on the strict rows using the **union** of shared
  `related_form_group_id` and exact numeric row equality within any of FS01,
  FS04, FS05 or FS07. Any chain of matches stays together, even if members
  have different labels. The frozen related-form IDs already encode phase 3
  links across views. Excluded structures do not add new vector or scaffold
  links.
- For the holdout and primary CV, also link every shared nonempty
  `scaffold_id` (the phase 3 Bemis–Murcko scaffold). The 153 empty Murcko
  scaffolds signify that the parent had no scaffold; they are not a shared
  scaffold ID. These structures still obey the related-form and exact-vector
  constraints. Missing required identity or related-form metadata fails the
  rule.
- Use `StratifiedGroupKFold` with shuffle enabled. For the holdout, generate
  five scaffold-grouped candidate partitions (seed 42). Select the candidate
  minimizing the sum of squared relative deviations from the target count
  for each class (20% of that class), breaking ties by first candidate in
  splitter order. The final row fraction must be within two percentage points
  of the target. On the remaining structures, generate the primary scaffold
  folds (seed 43) and secondary grouped random folds (seed 44). The secondary
  folds use the related-form/exact-vector components, so scaffolds can recur
  within that CV design. The allocator uses labels for stratification and
  does not use model performance.

## Feasibility and leakage checks

| Partition | Structures | BBB+ (`y=1`) | BBB− (`y=0`) |
|---|---:|---:|---:|
| Strict A+B | 2,291 | 1,842 | 449 |
| Development | 1,832 | 1,473 | 359 |
| Final holdout | 459 | 369 | 90 |
| Scaffold CV validation, per fold | 365–367 | 294–295 | 71–72 |
| Grouped random CV validation, per fold | 366–367 | 294–295 | 71–72 |

Both classes are present in every validation fold and training complement.
Each development structure appears in exactly one validation fold per design.
There are 2,046 strict related-form/exact-vector components (largest: 5
structures) and 1,220 after adding scaffolds (largest: 151 structures).
The largest scaffold component contributes 151 of the 459 holdout structures.

The holdout/development boundary and all ten CV train/validation boundaries
have zero overlap in structure ID, full InChIKey, connectivity, parent ID,
nonempty tautomer-parent ID, related-form component or exact vectors in each
representation. The holdout and scaffold CV also have zero overlap in
nonempty scaffold IDs and scaffold components. The random CV folds share
93–106 nonempty scaffold IDs across their train/validation boundaries.

- **References:** Compare each individual token, scoped by source and version,
  through strict evidence membership. The holdout and development share
  49 of 50 distinct tokens. Scaffold CV shares 49–50 and grouped random CV
  shares 49–50 tokens per fold. Every structure on both sides of every
  boundary has at least one shared token. Reference overlap is audited
  without grouping by reference; these partitions do not establish
  independence by study.
- **Tautomers:** Enumeration is incomplete for 34 strict structures:
  32 hit the transform limit and two the tautomer limit. There are 25 in
  development and nine in the holdout. These rows retain the frozen
  connectivity and parent grouping, and contribute no tautomer-parent edge.
  Zero overlap in available tautomer IDs does not rule out undetected
  tautomer equivalence. Exact-vector checks also do not measure near-neighbor
  similarity.

## Outputs and replay

`make_splits` is an explicit target in [`Snakefile`](../Snakefile). It uses
[`config/validation.yaml`](../config/validation.yaml),
[`scripts/modeling/make_splits.py`](../../scripts/modeling/make_splits.py),
and the existing `envs/tracking.yaml` environment (NumPy 2.5.5,
scikit-learn 1.10.0).

| Output | Contract |
|---|---|
| `$DATA/BBB_permeability/phase2-2026-12-18-v1/validation/development.tsv` | `row_index`, `structure_id`, `y`, `scaffold_fold`, `random_fold`. Fold IDs are zero-based. One row per development structure. |
| `$DATA/BBB_permeability/phase2-2026-12-18-v1/validation/holdout_ids.tsv` | One `structure_id` per holdout structure. IDs only. |
| [`results/split_qc.tsv`](../results/split_qc.tsv) | Aggregate split checks. For shared keys, `count` is the intersection size and `denominator` is the union size; a blank denominator means no comparison base. Absent tautomer status rows have count zero. |
| `logs/make_splits.log` | Rule log with input hashes and library versions. |

Use the development manifest to select feature rows and labels for any later
CV. The holdout index is separate; the split generator reads the frozen
benchmark labels for allocation and publishes only aggregate holdout class
counts. The benchmark itself is still available in the frozen inputs.

From `BBB_permeability/` with Snakemake 9.24.0 in `genomic-variants`, restrict
execution to the split rule so missing or stale upstream products cannot trigger
regeneration:

```sh
snakemake -n --use-conda --cores 1 --allowed-rules make_splits -- make_splits
snakemake --use-conda --cores 1 --allowed-rules make_splits -- make_splits
```

Readback verified the output schemas, membership, offsets, labels, class
support, and the overlap and coverage counts for all 11 comparisons.
A forced replay (`--force` before `--`) produced three byte-identical outputs.
The SHA-256 digests and modification times of 21 phase 2/3 products were
unchanged, and the final named dry run scheduled no jobs.
