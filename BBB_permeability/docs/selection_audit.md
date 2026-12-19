# Phase 2B — Who remains after structure linkage?

This diagnostic uses the frozen phase 2 evidence table. It neither assigns new
labels nor changes eligibility. The unit is a B3DB record, not an independent
experiment or necessarily a unique standardized parent compound.

## Primary cohort (A+B)

| Published class | Before linkage | Matched | Retained |
|---|---:|---:|---:|
| BBB+ | 3,416 | 1,842 | 53.92% |
| BBB− | 1,263 | 450 | 35.63% |

The BBB+ fraction rose from 73.0% to 80.4%. A model calibrated in this subset
cannot be assumed calibrated for the original benchmark population. Balancing
classes during fitting would not recover the chemistry missing from either class.

### Where the 18.29 percentage-point gap comes from

| Recorded quarantine reason | BBB+ | BBB− | Contribution (percentage points) |
|---|---:|---:|---:|
| PubChem identifier not found | 438 | 302 | 11.09 |
| Unspecified source stereochemistry | 1,115 | 482 | 5.52 |
| Structure disagreement | 21 | 27 | 1.52 |
| Unresolved multicomponent structure | 0 | 2 | 0.16 |

For each reason, subtract its fraction of all 3,416 positives from its
fraction of all 1,263 negatives. The largest loss by count is not the largest
contributor to differential retention. These are first recorded dispositions:
other issues can coexist. A failed identifier lookup is not evidence that a
compound is absent from PubChem or that it is BBB−.

An alternative decomposition stratifies by source group and query route.
Differences in stratum weights account descriptively for 7.88 points; the
remaining 10.41 points reflect differences within strata. These quantities
partition the same gap as the table above and should not be added to it.
Route is determined by identifier availability, not randomly assigned.

Reproduce with `snakemake --use-conda --cores 1 results/retention.tsv` in
the project directory. In [retention.tsv](../results/retention.tsv) select
`primary`, `all_groups`, `all_routes` and `analysis=retention` for the first
table. In [quarantine_reasons.tsv](../results/quarantine_reasons.tsv) select
the same cohort, group and route with `all_classes` for the gap contributions.
Do not sum overlapping subtotals.

## Does unspecified stereochemistry mean the records disagree?

No. In [stereo_audit.tsv](../results/stereo_audit.tsv), 2,281 of 2,355
records quarantined for unspecified stereochemistry have the same isomeric
graph as their PubChem candidate, including the same missing assignments.
This includes 1,775 entirely unspecified and 506 partially specified pairs.
Of the other 74, 47 have disjoint enumerated stereochemical completions, one
has an additional compatible assignment in PubChem, and 26 differ even with
stereochemistry removed. Graph comparison does not identify the tested form.

**Sensitivity proposal, not a change to eligibility.** Among A+B, the matching
graph subset contains 1,102 BBB+ and 454 BBB− records. Counting them alongside
the 2,292 strict matches would yield at most 3,848 candidate rows before
deduplication and provenance review. This would still retain different fractions
of positives (2,944/3,416) and negatives (904/1,263). Keep the strict cohort
as the reference; evaluate any broader definition separately only after approval.
Do not impute a stereoisomer or assume a racemate.

## Transfer is not external validation

Among 1,395 matched C records, none share a full InChIKey with A+B, but 526
share its connectivity block. All 15 distinct C reference tokens appear in
A+B, and every C record shares at least one token with the primary cohort.
For 130 C records, a single primary counterpart shares both the block and
a token. See [transfer_overlap.tsv](../results/transfer_overlap.tsv).
Shared resource identifiers do not prove that the same assay was reused.
Connectivity alone does not replace parent, tautomer and scaffold checks.

Two cases require source-level interpretation:

- Records 1280 (B) and 6110 (C) share connectivity and R27/R30 but differ
  at three tetrahedral centers. The aggregates do not resolve experimental
  independence. Keep related forms together when defining evaluation groups.
- Record 3926 has the name ritonavir but its recorded structure and linked
  CID 100005076 describe a different formula (C19H25N3O5). The snapshot
  cannot resolve whether the label follows the name or structure. Check
  the underlying source tables before making any correction or exclusion.
  [B3DB Table 1](https://www.nature.com/articles/s41597-021-01069-5/tables/2)
  maps R16 to [Gao et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC5860495/)
  and R10 to [Miao et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC6584536/).
  Neither searchable article body contained the literal name or CID. The
  supplementary records were not assessed; the discrepancy remains unresolved.

Run `snakemake --use-conda --cores 1` from the project directory with the
local tracking server running. The identity rule reads frozen responses.
The [audit run](http://127.0.0.1:5000/#/experiments/3/runs/07f7008dd9414df38a15df8242daf750)
tracks 20 inputs; the source manifest, compound, evidence and linkage QC
hashes match the pre-audit run.
