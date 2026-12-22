# Phase 3 — Derived cohorts and feature representations

This workflow implements the [approved phase 3 decision](decisions.md) as
downstream views of the frozen Phase 2 evidence. The target remains the
published B3DB class. Record-level files and arrays are written under
`$DATA/BBB_permeability/phase2-2026-12-18-v1/features/`. Each matrix uses
the same structure index; the labels and data required for split design
live in separate tables.

## Cohorts and identity

| View | Eligibility |
|---|---|
| `strict_primary` | Matched A/B evidence, excluding B3DB source record 3926. |
| `expanded_primary` | Strict primary plus A/B unspecified-stereo quarantines whose source and unique frozen PubChem candidate agree on the isomeric graph and standard InChI. If a source InChI was supplied, it must also agree. Missing stereochemical assignments remain missing. |
| `matched_transfer` | Matched C evidence only. Internal transfer, with shared and unshared connectivity reported against each primary view. |

D is excluded from all three views. Record 3926 remains present in the
reversible evidence mapping under its approved name/structure quarantine.
Its benchmark label is unchanged in the frozen evidence. Expansion checks
read verified PubChem responses already listed in the frozen manifest.
Unexpected contradictions in an eligible identity or its labels within a
view cause the cohort rule to fail before it publishes results.

A feature identity is one exact canonical RDKit isomeric SMILES. Its
`structure_id` is `structure-` followed by the SHA-256 digest of that UTF-8
SMILES. The numeric matrices retain the graph's formal charges, isotopes
and represented stereo without imputing missing assignments. A structure
can occur in more than one view without being replicated in the arrays.
The published class appears once per view and structure in `labels.tsv`,
with its count of eligible evidence records.

### Related forms, scaffolds and references

- `connectivity` is the first block of the standard InChIKey. It exposes
  cross-cohort structural relatedness at that resolution.
- `parent_id` hashes the canonical SMILES of the largest fragment (organic
  preference) after removing stereochemistry from the grouping copy. No
  neutralization is performed. `tautomer_parent_id` hashes the canonical
  RDKit tautomer of that parent, using the configured enumeration limits.
  If enumeration is incomplete, the tautomer ID is empty and the
  enumeration status is recorded. Both are grouping metadata.
- `related_form_group_id` marks the connected component formed by any shared
  connectivity block, parent or tautomer-parent ID. Scaffold groups are
  separate: `scaffold_id` hashes the non-generic RDKit Bemis–Murcko scaffold
  from the stereo-stripped parent. A structure with no scaffold has a blank
  ID; missing grouping IDs never create edges.
- The reference field is split on `|`, trimmed and deduplicated per evidence
  record. Token comparisons are scoped to source and release. For C,
  `transfer_overlap_flags.tsv` reports shared full InChIKey, connectivity,
  parent, tautomer-parent, related-form group, scaffold and reference. It
  also reports whether both a connectivity block and a token coincide with
  the same eligible primary record.

These groupings are diagnostics for later validation design. A shared token
does not establish duplicate experiments; a missing match does not establish
independence. The graph-derived groups do not identify the assayed salt,
tautomer, or stereoisomer.

## Representations

[`config/features.yaml`](../config/features.yaml) records the feature and
grouping parameters; the feature dictionary defines every ordered column.
The numeric arrays use zero-based row and column indices.

| Set | File | Columns | NumPy dtype | Definition |
|---|---|---:|---|---|
| FS01 | `FS01.npy` | 12 | `<f8` | MolWt, MolLogP, TPSA, NumHDonors, NumHAcceptors, NumRotatableBonds, FormalCharge, NumAromaticRings, RingCount, FractionCSP3, MolMR, HeavyAtomCount. TPSA uses the RDKit N/O definition; rotatable bonds use RDKit's Strict definition. |
| FS04 | `FS04.npy` | 167 | `\|u1` | Standard RDKit MACCS vector with reserved constant-zero bit 0 retained. |
| FS05 | `FS05.npy` | 2,048 | `\|u1` | RDKit Morgan radius 2 bit fingerprint with chirality and bond types enabled; count simulation disabled. |
| FS07 | `FS07.npy` | 2,060 | `<f8` | FS01 columns followed by FS05 columns, with fingerprint bits promoted to `float64`. |

The matrices are C-order NumPy arrays (`allow_pickle=False`); they contain
no IDs, labels, eligibility flags, or study metadata. Feature-row
duplication is distinct from a repeated molecular identity: fingerprint
collisions and chemically different structures with the same descriptor
values can yield identical vectors.

## Outputs and replay

| Output | Rule | Contract |
|---|---|---|
| `features/row_index.tsv` | `build_feature_cohorts` | One row per exact structure, sorted by `structure_id`; `row_index` is the offset in all four arrays. Includes the preserved isomeric graph, InChI, key and grouping IDs. |
| `features/cohort_membership.tsv` | `build_feature_cohorts` | One row per frozen evidence record, keyed by source, version and source record ID; includes the source line, retained identity provenance, disposition and three membership flags. |
| `features/labels.tsv` | `build_feature_cohorts` | One row per view and structure; `published_class` and supporting `evidence_count`. |
| `features/references.tsv` | `build_feature_cohorts` | One row per source record and per distinct nonempty reference token. |
| `features/transfer_overlap_flags.tsv` | `build_feature_cohorts` | One row per transfer structure and each primary comparison view. |
| [`results/structure_qc.tsv`](../results/structure_qc.tsv) | `build_feature_cohorts` | Aggregate source reconciliation, per-view class and group counts, grouping coverage and C overlap. |
| `features/FS01.npy`, `FS04.npy`, `FS05.npy`, `FS07.npy` | `compute_feature_matrices` | One numeric row per `row_index.tsv` row. |
| [`data/feature_dictionary.tsv`](../data/feature_dictionary.tsv) | `compute_feature_matrices` | Feature set, zero-based column index, name, stored dtype, unit, definition and parameters. |
| [`results/feature_qc.tsv`](../results/feature_qc.tsv) | `compute_feature_matrices` | Dimensions, dtypes, nonfinite and zero-row counts, unique vectors, excess duplicate rows and groups of identical vectors, artifact hashes and library versions. |

`features/` in this table is relative to the frozen snapshot under `$DATA`,
whereas `data/` and `results/` are relative to this project. Duplicate rows
are counted as `rows - unique_feature_rows`; `duplicate_feature_groups`
counts feature vectors appearing at least twice. Nonfinite values fail
feature generation before publishing its matrices.

From the project directory, use Snakemake 9 in `genomic-variants`. These
targets use the existing locked `bbb-linkage` environment and do not
invoke MLflow tracking:

```sh
snakemake -n --use-conda --cores 1 results/structure_qc.tsv results/feature_qc.tsv data/feature_dictionary.tsv
snakemake --use-conda --cores 1 results/structure_qc.tsv results/feature_qc.tsv data/feature_dictionary.tsv
```

For a forced reproducibility check of the two rules, add
`--forcerun build_feature_cohorts compute_feature_matrices` and compare
SHA-256 hashes of all nine snapshot outputs and the three project TSVs.
The rule logs are `logs/build_feature_cohorts.log` and
`logs/compute_feature_matrices.log`. The former rule takes frozen evidence,
compounds and manifest plus cohort/grouping configuration; the latter takes
the derived row index and representation configuration. The shared lock is
`envs/bbb-linkage.linux-64.pin.txt`.

## Frozen snapshot results

| View | Structures | BBB+ | BBB− |
|---|---:|---:|---:|
| Strict primary | 2,291 | 1,842 | 449 |
| Expanded primary | 3,847 | 2,944 | 903 |
| Matched transfer | 1,395 | 807 | 588 |

All 7,807 source records reconcile. Expansion added 1,556 records; 41 other
A/B unspecified-stereo quarantines failed exact isomeric graph agreement.
The three views share a 5,242-row index. No exact full key is shared by C and
either primary view. In C, 526 structures share connectivity with strict
primary and 841 with expanded primary, leaving 869 and 554 without shared
connectivity, respectively. All 1,395 C structures share a reference token
with each primary view; 130 and 394, respectively, share both a connectivity
block and a token with a single primary record.

There are 3,224 related-form groups. Tautomer enumeration completed for 5,105
structures; 118 hit the transform cap and 19 the tautomer cap. The latter
137 retain their connectivity and parent grouping but have no
tautomer-parent ID, so overlap based on that ID has incomplete coverage.

With RDKit 2026.09.3 and NumPy 2.5.5, all feature values are finite. Excess
duplicate rows relative to distinct feature vectors are 2,013 in FS01,
2,156 in FS04, 77 in FS05 and 65 in FS07. The artifact digests and
duplicate-group counts are in `results/feature_qc.tsv`.

The two named rules were run twice, including a forced replay. All 12
feature artifacts were byte-identical and a final dry run scheduled no
jobs. Readback verified the evidence mapping, view labels, reference
tokens, matrix hashes and exact FS07 concatenation.
