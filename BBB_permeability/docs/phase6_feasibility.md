# Phase 6 — Feasibility of logBB and transport targets

**2026-12-20 · Source review, development inventory and numerical audit · No modeling criteria adopted**

**Decision:** Following the development-only R47 audit, the user deferred experimental logBB regression. The current investigation concerns [transport evidence](transport_feasibility.md). No additional model has been approved.

This review uses the [source audit](source_audit.md), [protocol](protocol.md), [decisions](decisions.md), and [linkage documentation](linkage.md). The initial inventory measures existing field availability, not coverage of eligible assays. After that inventory, the user authorized retrieval and comparison of the pinned numerical file only. The sealed binary holdout was not evaluated.

## What is available now

The [inventory](../results/evidence_inventory.tsv) links the 1,832 strict development
structures to their original categorical records using the frozen membership and
source record keys. It found one linked record per structure. All 484 numeric
values were in categorical group A. The 1,348 group B records had no numeric
value. Do not impute a value from a class or threshold. In particular, a reported
zero is a value, not missing data.

| Existing field or grouping | Result |
|---|---:|
| Numeric aggregate logBB | 484 / 1,832 (26.4%) |
| Minimum / Q1 / median / Q3 / maximum | −2.40 / −0.37 / 0 / 0.48 / 1.64 |
| Structural components represented | 318 |
| Largest component, counting numeric rows only | 12 |
| Distinct nonempty scaffolds / structures without a scaffold | 262 / 75 |
| Numeric records with more than one reference token | 370 / 484 |
| Distinct reference tokens | 34 |
| Numeric counts in existing folds 0–4 | 102 / 107 / 101 / 98 / 76 |

Components were reconstructed on **all** development structures using the
original four representations and grouping rules, then counted on the numeric
subset. Folds describe the previous binary design only. Reference tokens can
denote compilations or repeat an underlying experiment. The 34 tokens are not
34 independent studies. The 1,832 records are curated benchmark labels with
no individual assay metadata. Substrate status, passive permeability and
directional BBB transport are unknown from this evidence; no negative labels
can be counted from absence.

Independent review reproduced the six inventory rows. Of 34 reference
tokens, 32 appear in all five folds. The categorical class derived from
logBB cannot serve as an independent regression feature or validation source.

The [MLflow inventory](http://127.0.0.1:5000/#/experiments/3/runs/2781046f00b74692af5549e1456bab49)
links the frozen evidence and feature runs. Reproduce from the project directory
with `snakemake logs/evidence_inventory.run --use-conda --cores 1 --allowed-rules evidence_inventory`.

## What the candidate endpoints mean

- **Experimental logBB** describes the extent of brain distribution at a specified sampling or equilibrium context. A total brain-to-plasma ratio, a total brain-to-whole-blood ratio, an unbound partition coefficient (`Kp,uu,brain`), and a permeability rate are different endpoints. Recover the original value, scale and log base, concentration basis and matrices, species, dose, route, time and equilibrium context, tested form, study, qualifiers, and uncertainty where reported. A curated compound-level aggregate may summarize experiments; it does not identify a primary measurement, and the binary class cannot reconstruct the numerical value.
- **Passive-permeability proxy** refers to a measured endpoint under a named assay protocol, such as PAMPA. Effective, intrinsic and apparent permeability and calculated estimates are distinct. A low result can be negative for the specified assay only under a justified assay-specific rule. Artificial-membrane permeability does not establish passage across the BBB in vivo or distinguish uptake from efflux.
- **Transporter substrate status** refers to a named transporter, species and functional assay. For a BBB influx or efflux claim, additionally trace transporter localization, the barrier model, direction relative to blood and brain, and controls that isolate the transporter's contribution. Transport in a non-BBB system can support an explicitly scoped assay proxy. Inhibition, binding, induction and expression do not show that the tested compound is transported. A compound can be both substrate and inhibitor; evidence for efflux does not establish brain entry.
- **Negative, unknown and conflicting** are separate states. A negative requires testing for the same endpoint under interpretable conditions, with suitable controls and sensitivity to support the call. No record, generic inactivity, an unrelated assay, inadequate controls or an uninformative measurement limit leaves the endpoint unknown, or the observation excluded with a reason. Record unresolved disagreements among comparable results as conflicts; differences between noncomparable conditions are not necessarily conflicts. Unknown or unresolved labels should contribute neither loss nor metrics in any later approved model.

## B3DB numerical candidate: initial metadata review

The [GitHub directory metadata at the existing project pin](https://api.github.com/repos/theochem/B3DB/contents/B3DB?ref=75dab1cc607bb7a03f3de5c576cffd223e767844) and the [pinned loader](https://github.com/theochem/B3DB/blob/75dab1cc607bb7a03f3de5c576cffd223e767844/B3DB/b3db.py) identify the base numerical file as **`B3DB/B3DB_regression.tsv`**, a tab-delimited file at commit `75dab1cc607bb7a03f3de5c576cffd223e767844`. GitHub reports blob `5867a69a18a36cdccef7a3bfb03d13c70165889c` and 378,224 bytes; these are repository metadata, not a locally computed digest or size. The [February 2021 listing](https://api.github.com/repos/theochem/B3DB/contents/B3DB?ref=0ec04a3ffb1b9b53ddc5f8c24e94d3ced807cb6d) gives a different blob for this path, so the base classification file's unchanged history does not imply unchanged regression bytes. The repository declares CC0 1.0; any separately retrieved upstream data have their own terms.

The [published schema](https://www.nature.com/articles/s41597-021-01069-5/tables/3) documents compound and IUPAC names, SMILES, PubChem CID, floating-point logBB, InChI, reference, group and comments for the numerical data. The [pinned README](https://github.com/theochem/B3DB/blob/75dab1cc607bb7a03f3de5c576cffd223e767844/README.md) also documents a `NO.` field and a ten-column frame. BBB+/BBB− and the threshold field are classification-only. This verifies the documented schema; the exact on-disk header, column order, and payload contents were not checked. The base numerical schema does not provide structured measurement-level species, matrices, timing, assay conditions, censoring or uncertainty. The descriptor's prose says brain-to-plasma while its equation labels the denominator `C_blood`; the name `logBB` alone cannot resolve the matrix.

The [descriptor's curation section](https://www.nature.com/articles/s41597-021-01069-5#Sec7) reports **1,058 numerical compounds** across groups A–D. Numerical A has one distinct value, B and C use averages, and D uses the most frequent value under the authors' rules. Even one distinct value can be reported by multiple compilations. **Categorical A** is the thresholded numerical set in the original publication, using the authors' −1 threshold. These group letters have different meanings in the two files. The [Phase 2 linkage audit](linkage.md#verified-linkage-results--2026-12-18) recorded 624 categorical A identity matches out of 1,058 before later exclusions and partitioning. Phase 2 preserved any reported aggregate logBB alongside the categorical record. These are documented linkage counts, not counts of eligible regression compounds, comparable observations, or independent studies. The two B3DB views should be treated as overlapping by design, and exact pinned-file overlap remains unmeasured.

## Authorized numerical snapshot

On 2026-12-20 the workflow retrieved the [pinned numerical TSV](https://raw.githubusercontent.com/theochem/B3DB/75dab1cc607bb7a03f3de5c576cffd223e767844/B3DB/B3DB_regression.tsv).
The exact ten-column header, 378,224 bytes, Git blob and 1,058 distinct
record numbers were verified. The local SHA-256 is
`1be4e33ab1fa1d99897541b6e0a9a00cd6061cf970a36dc838e640407735eba1`.
The immutable file and HTTP receipt live separately under
`$DATA/BBB_permeability/phase6-b3db-numerical-v1/`. The workflow verified
the same bytes in offline replay. Restore this snapshot before rerunning;
initial retrieval requires `PHASE6_ACQUIRE_SNAPSHOT=phase6-b3db-numerical-v1`.

```sh
snakemake logs/regression_audit.run --use-conda --cores 1 \
  --allowed-rules fetch_regression link_regression compare_regression
```

Record numbers are scoped to each file. The classification file's logBB
field is read for all strict development rows to count availability. Values
from the numerical file are read only for exact development links.
Compare decimal values without rounding and
references as distinct, trimmed tokens rather than matching strings in
source order. Keep multiple matches separate and do not average them.
Only aggregate outputs and source metadata are copied to MLflow.

### Cross-file findings

The [linkage table](../results/regression_linkage.tsv) counts all 1,058
numerical records against the **development-only** index. A record outside
this index is not necessarily invalid. The [overlap table](../results/regression_overlap.tsv)
instead counts development structures. A match requires the same canonical
isomeric graph, regenerated standard InChI and full key, and concordant
reported identifiers when present. Neither names nor row numbers establish
identity. Numerical CIDs appear as pipe-delimited integral decimals; repeated
values collapse to one ID, `nan` is missing, and multiple distinct IDs are
flagged. This parsing does not alter the original bytes.

| Check | Result |
|---|---:|
| Categorical structures with aggregate logBB | 484 |
| Unique exact numerical matches | 471 (97.3%) |
| Identical decimal values / identical reference sets | 471 / 471 |
| New numeric values on previously missing development rows | 0 |
| Development structures with multiple exact numerical records | 0 |
| Unresolved categorical structures with logBB | 13 |
| Numerical curation groups A / B / C / D among matches | 111 / 282 / 1 / 77 |

Of the 13 unresolved structures, 12 appeared among candidates for records
with discordant InChI and CID, and one appeared for a record with two CIDs.
These are candidate flags, not confirmed cross-file identities. No numerical
outcome was compared for these rows. Do not carry over the classification
file's group definitions to the numerical groups.

The [34 reference tokens](../results/regression_references.tsv) and complete
agreement of the 471 matched aggregates support **shared provenance**, not
independent validation or additional sample size. The numerical file adds
curation history, not assay-level evidence. Neither view resolves species,
matrix, time or comparable measurement support. Defer experimental regression
until a primary-source audit can establish those properties. A curated-label
benchmark would be a different question and requires separate approval.

[Local MLflow audit](http://127.0.0.1:5000/#/experiments/3/runs/2ff6bded7e98490aac38a556f1a4fcc9)

Independent review reproduced the three audit tables and all 13 unresolved
identity flags. The 34 tokens account for 3,615 structure–token pairs on
the categorical side and 3,471 among exact matches, all shared between
files. These codes identify cited sources, not necessarily primary publications.

### Bibliographic tracing (2026-12-20)

The [citation catalog](../data/reference_catalog.tsv) cross-references
[B3DB Table 1](https://doi.org/10.1038/s41597-021-01069-5) with the
[pinned bibliography](https://github.com/theochem/B3DB/blob/75dab1cc607bb7a03f3de5c576cffd223e767844/data_curation/raw_data/raw_data_summary.tsv)
(SHA-256 `621c6f50d52988ca61e9aeca2cd4d5ae2368570d96eb56b9af602121da745a39`).
The 34 codes lead to 33 article DOI candidates and one thesis (R46).
The [university repository](https://repositorio.unal.edu.co/handle/unal/63734)
identifies the thesis author as Catrin Yojana Mendoza Valencia.
For R22 the bibliography names the BBB paper
([part 2](https://pubmed.ncbi.nlm.nih.gov/10430548/)), but the B3DB paper's
reference 48 names the intestinal absorption paper
([part 1](https://pubmed.ncbi.nlm.nih.gov/10430547/)). Keep the conflict
open: the catalog records the pinned candidate, not an adjudication.

[Reference support](../results/reference_support.tsv) counts structures
per code among 471 exact links. A single code occurs on 111 structures;
360 have multiple codes. R47 is the sole code for 55 of the 111 and is
therefore a useful starting point for tracing upstream citations. Of 561
possible code pairs, 511 share at least one structure. R18/R26, R22/R32
and R38/R41 have identical sets of 154, 13 and 135 structures respectively.
These counts describe the restricted sample: shared structures alone do
not prove duplication of measurements or even identical source datasets.

Reproduce with `snakemake logs/reference_support.run --use-conda --cores 1
--allowed-rules reference_support` after restoring the approved numerical
audit. The [MLflow run](http://127.0.0.1:5000/#/experiments/3/runs/fada6392c80345ca96f5b7c88b3451b0)
tracks the overlap table, not the manual literature review.

The [R47 bibliography trace](r47_trace.md) screens 103 upstream citations.
The supplement contains partial comparator labels but no dedicated species
or sampling-time fields. A species mentioned in an abstract cannot be
assigned to a particular B3DB record from that fact alone. The next
evidence unit to verify is the original experiment and its connection
to an exact development structure, not another citation count. Independent
review confirmed seven DOI matches between R47's bibliography and R4,
R12, R21, R36, R38, R45 and R48. These links alone do not prove repeated
measurements. R25 was used for external validation with reported compound
overlap.

### What the 34 sources establish

The [document screen](../data/reference_screen.tsv) records the source URL,
locator and evidence available on 2026-12-20. Each row describes a cited
document, not an individual measurement. Access ranged from repository
metadata and abstracts to full text. “Unknown” means the material screened
did not establish the field. The evidence categories describe the sources'
roles in this audit, not training labels or a judgment on a paper's quality.

| Role in the logBB evidence trail | Documents |
|---|---:|
| Models relying on secondary data | 27 |
| Reviews | 2 |
| Compilation of partition data | 1 |
| Experimental separation methods (R42, R50) | 2 |
| Membrane simulation (R31) | 1 |
| Thesis combining analytical work and modeling (R46) | 1 |

Only four entries specify a species or broad animal group for the relevant
data: R3, R20, R40 and R48. Even these statements do not establish a species
for every matched compound. Six entries mention equilibrium or steady state;
neither term provides a sampling schedule. The screen did not establish
compound-specific collection times. Do not treat retention or migration
measurements, simulated transport or the thesis's analytical work as
measurements of brain exposure.

R3, cited on 137 exact matches, illustrates the problem. Its
[abstract](https://pubmed.ncbi.nlm.nih.gov/16886177/) describes an in-vivo
rat compilation combining blood, plasma and serum (207 compounds, 233
observations). The combined in-vivo and in-vitro analysis covers 302
compounds and 328 observations. A citation alone does not identify the matrix or experiment
for a given structure. R18 explicitly draws on R26, which helps explain
their identical development support. Reuse of a source does not identify
which individual observations were repeated.

**Recommendation:** defer experimental regression. No comparable set of
structure-linked primary observations has been established. This is not
evidence that the original measurements do not exist.

### R47 follow-up

The [record trace](r47_trace.md) matched 53 of the 55 R47-only development
structures to the supplement. Two InChI-only candidates remain masked.
The [conditions screen](../data/r47_conditions.tsv) covers the 15 cited
papers (five full texts and ten abstracts). Ten structures have an
identifier in a cited primary paper, one has a secondary lead via review
98, and 42 have no confirmed individual lead. None of these links verifies
which measurement was selected for R47. The two masked candidates are
outside this 53-structure denominator.

For example, the eight plasma-tagged entries include one mouse study with
both calculated and measured data, four links to a baboon PET study and
three links to a mouse study reporting brain/plasma concentrations at
1 and 2 hours. Combining these as a single experimental target would
require assumptions not supported by the supplement. No experimental
training population was selected. A model of published B3DB aggregates
would require separate approval and an explicit benchmark interpretation.

## Source-by-source assessment

Source details and access checks other than the B3DB verification above come from the [Phase 1 audit](source_audit.md). Published counts and declared fields describe source scope; they are not counts of eligible labels for this project.

| Source | Available metadata and possible use | Missing evidence or permission |
|---|---|---|
| **B3DB** | 471 verified development matches with concordant aggregate logBB and reference sets. Candidate for tracing experimental distribution. | Recover primary values and context; distinguish original experiments from reprints, measurements from aggregates, and comparable strata from heterogeneous conditions. No passive or transporter labels follow from logBB. |
| **PubChem** | Frozen CID, InChI, full InChIKey and stereo-aware SMILES support identity checks under the existing approval. | The approved scope supplies no endpoint evidence; a standardized CID alone does not establish the tested salt, mixture or stereoisomer. New queries or bioassays would require separate scope and provenance review. |
| **ISTransbase** | Documents substrate and inhibitor records, species, systems, doses, times, references and transport/kinetic measures such as apparent permeability and efflux ratio when available. | Live release and export completeness unresolved. Verify original assays, target and host species, direction, controls, tested negatives and BBB context. Resolve noncommercial use and share-alike terms, then freeze an approved export and deduplicate upstream imports. |
| **Metrabase** | Publisher supplements for v1.0 document substrate/non-substrate interactions, including experimentally tested negatives. The conflict-excluded supplement is the narrower candidate; the full legacy portal is retired. | Recover assay conditions, controls, direction and origin for each counted call. Supplement curation collapses some structures and does not distinguish stereoisomers. Resolve exact supplement and upstream rights, assess lineage overlap with other compilations, and verify BBB relevance rather than assuming it. |
| **PerMM** | Documents separate experimental and calculated values; experimental exports are advertised for several systems, including bilayer, PAMPA and cell models. Candidate for a narrow measured passive proxy. | Exact release, exported fields, and reuse rights for upstream compilations are unresolved. Confirm experiment versus estimate, original study, membrane and pH, units, intrinsic versus effective/apparent measures, and same-protocol support. Mixed BBB/cell/membrane measures cannot serve as one proxy. |
| **ChEMBL** | Versioned ChEMBL 37 links activity, assay, target, molecule, document and source IDs; values, units and inequality relations can support targeted assay discovery. | Agree on exact assays and role, target confidence and species versus host, original measurements, direction, controls, and what supports an explicit same-assay negative. Generic activity or pChEMBL is insufficient. Verify attribution and reuse, overlap with upstream studies and mirrors, and support for any narrowly defined target. |
| **TDC** | `PAMPA_NCATS` and its marketed-drug set describe a specific high versus low-to-moderate noncellular assay. `BBB_Martins` provides binary benchmark labels and shares lineage with B3DB. | For PAMPA, confirm membrane, pH, original cutoff, exact version and file rights, and compound/study overlap before any proxy use. Neither set validates active transport. The project has ruled out intact `BBB_Martins` as independent validation; it cannot substitute for continuous logBB or primary records. |
| **Cornelissen et al.** | Methodological example for separate proxy endpoints and overlap-aware interpretation. | Its compiled sets reuse B3DB-related studies, ChEMBL and Metrabase. Some proxy labels do not establish explicit transport negatives; compilation reuse rights are unresolved. Cite the method only for this review. |

## Archived logBB pilot proposal (deferred)

1. **Approve and bound the scope.** Start from the frozen B3DB lineage and a predeclared slice of already-linked strict development identities. Prefer one species and one defined total brain-to-plasma sampling context as the first experimental question. Set the scope before inspecting primary measurements. The authorized numerical file can provide a reference trail. Approve any bounded primary-document retrieval explicitly. Do not broaden to a second database or proxy to fill gaps.
2. **Trace and reconcile evidence.** If authorized, record original observations and study identifiers separately from the two curated B3DB views, retain reported qualifiers and tested forms, and link duplicates or mirrors back to their source experiment. Record which references lead only to secondary compilations or to inaccessible measurements. Quarantine ambiguous links and keep incompatible measurements in separate strata. Keep the activity confined to the approved development slice, without inspecting binary holdout outcomes or moving partition boundaries.
3. **Report support and stop for review.** In a later approved `results/label_coverage.tsv`, distinguish curated compounds, verified structures, unique observations and independent studies. Report missingness, exclusions, conflicts, censoring, comparable range and distribution, source/species/assay strata, and scaffold and prospective fold support, with denominators. Audit exact identity, related-form, scaffold and study/experiment overlap using permitted metadata, including potential leakage to the frozen binary evaluation. If traceability or support fails the approved gate, report a reason to defer. A coverage pass would permit a separate modeling decision only.

## Decisions required if logBB is reopened

Before any row-level pilot, record the approver, date, rationale and scope for these choices:

1. **Access and reuse:** the two aggregate B3DB files are approved for the audit only. Authorize or decline a bounded list or maximum number of primary sources and records. Specify whether frozen identity mappings suffice and where raw evidence, manifests, and aggregate summaries may be stored or shared.
2. **Endpoint:** select an experimental species, matrices, total versus unbound basis, sampling window or equilibrium definition, dose/route scope and log convention. Decide whether to allow a separately named *curated B3DB logBB benchmark* if primary context is insufficient, or defer logBB altogether. Approve any later passive proxy, named transporter assay, or BBB-direction mechanism as a separate endpoint.
3. **Evidence and linkage rules:** specify mandatory provenance, assay context and quality fields, treatment of missing metadata, identity/stereochemistry and related forms, permissible conversions, censoring, comparable replicate aggregation, deduplication, and conflict adjudication. For any later binary assay target, specify controls, measurement limits and rules for positives and explicitly tested negatives; define the mask for unknown and unresolved labels.
4. **Numerical feasibility gates:** set minimum eligible structures, distinct scaffolds, independent studies and train/validation fold support before reviewing the coverage used for eligibility. For logBB, set required comparable range and distribution, acceptable censoring/missingness and measurement uncertainty. For any later binary target, set minima separately for known positives and tested negatives and define the acceptable uncertainty.
5. **Validation and continuation:** approve a development-only partition and holdout protection, grouping by study and/or structure, overlap exclusions, and whether the claim is internal or requires demonstrably independent evaluation. After reviewing coverage and provenance, decide whether to defer or authorize a separate modeling protocol. No endpoint, cutoff, minimum, coverage result, or training decision is adopted here.
