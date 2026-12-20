# Transport evidence: what can be estimated?

**2026-12-20 · Phase 6 · Published evidence only**

The frozen binary SVM estimates a B3DB class. Neither its probability nor
its feature attributions identify a route across the blood–brain barrier
(BBB). The [logBB audit](phase6_feasibility.md) also concerns distribution,
which can reflect binding and multiple simultaneous processes. Neither
source supplies mechanism labels.

## Distinguishing the questions

| Question | Evidence to look for | What remains unknown |
|---|---|---|
| Is permeability high under one artificial-membrane protocol? | A measured result with membrane, pH, units, quality controls and an interpretable threshold | Passive entry into brain tissue in vivo |
| Is the compound transported by a particular protein? | Matched functional measurements with and without that transporter, retaining species, system and direction | The contribution of that protein at the BBB |
| Does the protein contribute to blood-to-brain or brain-to-blood transport? | BBB-relevant directional measurements with evidence isolating the contribution of the named protein | Generalization to other species, concentrations or exposure conditions |

These are candidate questions, not adopted labels. A compound can be
permeable in an artificial membrane and a substrate for an efflux pump.
The probabilities would not sum to one. Inhibition is a different endpoint
from substrate transport. An unknown result is never a negative.

## Biological context

- **Expression.** [Uchida et al., abstract](https://pubmed.ncbi.nlm.nih.gov/21291474/)
  quantified BCRP, P-glycoprotein and LAT1 in human brain microvessels.
  They also reported species differences and limits of quantification for
  several organic anion transporters. Expression supports investigation of
  a target. It cannot classify any of the 1,832 development structures.
- **Efflux.** A [paired human PET study](https://pubmed.ncbi.nlm.nih.gov/19910428/)
  examined a tracer before and after P-glycoprotein inhibition in five
  volunteers (abstract, Methods and Results). It illustrates the difference
  between a tracer studied as a substrate and the inhibitor used to probe
  its transport. Brain exposure can increase when efflux decreases.
- **Uptake.** In a [human endothelial cell model](https://pubmed.ncbi.nlm.nih.gov/34427144/),
  the authors used computational analysis of leucine uptake to infer
  contributions from multiple transporters (abstract). Uptake into cells
  alone cannot establish net delivery through a barrier or exclusive
  mediation by LAT1. The inferred contributions are not experimental
  compound labels.

These examples were consulted for interpretation only. No compounds from
them were looked up in the project or added to a dataset.

## A specific passive assay candidate: NCATS PAMPA-BBB

The [NCATS model page](https://opendata.ncats.nih.gov/adme/models/pampa_bbb)
points to PubChem **AID 1845228**. This assay uses an artificial membrane
containing porcine brain lipid extract in alkane. It has no endothelial
cells, active uptake or efflux machinery. A possible future question is
whether a compound shows **moderate-to-high permeability in this assay**.
It cannot be interpreted as the probability of passive entry into a human
brain. This is a separate candidate from TDC `PAMPA_NCATS` and the
[gastrointestinal membrane protocol](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1508612/description/JSON).
Do not copy class codes between them.

### Published and public denominators

The [aggregate table](../data/pampa_bbb_summary.tsv) transcribes
[Kato et al., sections 2.1–2.3, Table 1 and conclusion](https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/)
and the [PubChem summary](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1845228/summary/JSON).
The paper reports 1,958 unique compounds after standardization (1,794
internal, 164 validation). It explicitly describes the deposit as a subset.
The public summary counts 438 substance identifiers (SIDs) and 437 compound
identifiers (CIDs). These are two views of the same deposit. Neither
count measures overlap with development or the number of usable labels.
`NA` marks a category outside the corresponding source's counting scheme.

The summary gives 267 active and 171 inactive **CIDs**. If those two sets
cover the reported 437 CIDs, their intersection has size one. Other outcome
counts are zero. This is a discrepancy to audit, not a verified conflicting
experiment. Do not force one call per CID. Retain the original substance,
compound, assay and observation identifiers, analytical comments and
qualifiers. Determine whether standardization, repeat testing, rounding
or other circumstances explain the overlap before any adjudication.

### Measurement details and unresolved issues

- [Assay description](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1845228/description/JSON),
  protocol and result definitions: stirred double-sink method, 60 minutes
  at room temperature, UV readout, permeability in units of 10⁻⁶ cm/s.
  The paper lists phosphate buffer at pH 7.4 and brain sink buffer.
  Do not assume the same pH in both compartments. The paper describes
  the filter as the acceptor plate, while the deposit calls it the donor
  plate. Preserve both descriptions.
- In the paper, class **1** means low (≤10) and class **0** means
  moderate-to-high (>10) in those units. The deposit's comments use
  strict `<10` and `>10` for binary activity and overlapping phenotype
  ranges at 10. Flag equality and censoring for review. The reported
  activity score is capped at 100; it cannot replace the permeability
  field. No project threshold, orientation or conflict policy is adopted.
- The authors report assay controls in section 3.1 and 750 compounds
  shared with their pH 7.4 gastrointestinal assay in section 3.2. That
  overlap cannot be transferred to the TDC files or to B3DB. The study's
  validation split confers no independent-test status here.
- Accessed 2026-12-20, NCGC `ADME-PAMPA-BBB-Shah`, version 1 revision 2,
  last data change 2024-01-17. SHA-256 of returned JSON bytes:
  summary `8a410dd48f8fb5d9357bcfb26af040e85244cb7fa6624fc3ce1fa9f8086db455`;
  description `ee4fa72ade6d8beb5d1711d14dbd7af0bb6668a109921f86b52f9c446775fbeb`.
  These hashes cover metadata only. [NCBI policy](https://www.ncbi.nlm.nih.gov/home/about/policies/)
  distinguishes government-created information from potentially protected
  contributions. Verify contributor terms and attribution before a local
  record audit; public access alone does not establish redistribution rights.
  No substance records or individual results were retrieved during that
  initial screen. A separate local audit was subsequently authorized.

## Transporter evidence

The [published count screen](../data/transport_screen.tsv) covers 20
Metrabase targets, 27 ISTransbase table entries and one ChEMBL release
summary. A row represents an aggregate source statement. `role` is a
search grouping for uptake or efflux literature. It is not a measured
direction, exclusive function or BBB localization. In particular,
facilitated transport may be bidirectional. `unknown` means the screened
metadata do not give a usable count, including blank source cells.

| Target | Metrabase Sub | Metrabase nSub | ISTransbase substrate column |
|---|---:|---:|---:|
| ABCB1 (P-gp) | 566 | 469 | 2,911 |
| ABCG2 (BCRP) | 310 | 197 | 1,341 |
| SLC7A5 (LAT1) | 2 | unknown | not listed in screened table |
| SLC2A1 (GLUT1) | 5 | 1 | not listed in screened table |

- [Metrabase Table 1](https://link.springer.com/article/10.1186/s13321-015-0083-5/tables/1)
  counts compounds by action. `nSub` denotes a tested non-substrate.
  Summing published cells gives 2,010 Sub and 1,339 nSub across targets.
  These are neither unique compounds nor the 2,901 or 2,913 supplement
  interactions. The categories may overlap. The table is
  broader than either supplement. ABCB1 is the first candidate for
  investigating **explicit substrate tests** because both actions have
  substantial published support. The supplements collapse stereochemical
  distinctions. Primary records would need to restore tested forms and
  assay controls. Do not treat the table as 1,035 distinct ABCB1 labels.
- [ISTransbase Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC11214160/)
  gives substrate counts without a corresponding tested-negative column.
  The 27 counts sum to 10,616 across targets; the paper separately reports
  4,465 substrates and 51,053 substrate entries. The source includes
  imports. Inhibitors cannot fill the missing non-substrate counts.
  Do not add these figures to Metrabase,
  infer negatives from inhibitors or assign a species from a gene name.
- [ChEMBL 37](https://doi.org/10.6019/CHEMBL.database.37) offers assay and
  publication identifiers for potential follow-up. Release-wide totals
  do not resolve substrate testing. Transporter-specific searches and
  record-level checks are outside this screen.

The counts for LAT1 and GLUT1 in Metrabase provide little support for
training. The larger uptake tables for other proteins cannot be substituted
for BBB influx. No direct BBB mechanism target has established positive
and negative support in this project. The [source audit](source_audit.md)
details portal retirement, licensing and upstream data restrictions.
Metrabase v1.0 specifies CC BY-SA 4.0 and preserves integrated source
terms. [ISTransbase data terms](https://istransbase.scbdd.com/term/)
specify CC BY-NC-SA 4.0; the paper's CC BY 4.0 license covers the article.

## Scope of the approved pilot

Prioritize **one provenance and coverage audit** of AID 1845228. The
published protocol, public deposit and explicit activity categories
permit a bounded check. Its endpoint would be an artificial-membrane
proxy only. The [general PAMPA and PerMM screen](passive_screen.md)
explains why those broader sources should remain separate. If the priority
is specifically transporter function, the next candidate is a separate
ABCB1 substrate audit; it cannot be substituted for the passive assay.

Approved scope for AID 1845228: verify rights first, freeze the assay
metadata and permitted local records, resolve SID/CID discrepancies,
then report overlap and measurement provenance only for unambiguous
strict development matches. Keep unmatched results masked. Report
boundary, censored, missing and conflicting records without assigning
new classes. Do not expand the development population if overlap is low.
Training and redistribution of individual records remain outside scope.

## Pilot results: AID 1845228

Source: National Library of Medicine, [NCATS PAMPA-BBB](https://pubchem.ncbi.nlm.nih.gov/bioassay/1845228).
See [Kato et al.](https://doi.org/10.3389/fphar.2023.1291246) and
[access and attribution](pampa_rights.md). Neither NLM/NCBI nor NCATS
endorses this work. The CSV and record-level links remain local.

The [linkage audit](../results/pampa_linkage.tsv) reconciled 438 SIDs.
One CID occurred twice with identical submitted SMILES. It was outside
strict development. The public counts suggest an activity overlap, but
we did not inspect those two outcomes or adjudicate the discrepancy.
No conclusion about experimental replication follows from repeated IDs.

All 28 CIDs shared with development also matched the canonical isomeric
graph, regenerated standard InChI and full key. This covers **28/1,832
(1.53%)** development structures and 27 nonempty scaffolds. The other
410 SIDs were masked: 9 connectivity-only, 32 multicomponent and 369
without a development match. We did not normalize away counterions,
infer stereochemistry or inspect their individual assay results.

The [coverage table](../results/pampa_coverage.tsv) counts the original
PubChem categories, with one SID per exact match. The depositor reports
14 high and 5 moderate (19 active), and 9 low (inactive). All 28 analysis
comments are class notes. There are 27 unqualified numeric values and
one lower bound (`>`), retained as qualified. Among the 27, none equals
10 and none contradicts the strict activity inequalities. No exact
structure has repeated measurements, so repeatability is unassessed.

| Existing development fold | Active SIDs | Inactive SIDs |
|---|---:|---:|
| 0 | 3 | 0 |
| 1 | 10 | 0 |
| 2 | 3 | 0 |
| 3 | 3 | 7 |
| 4 | 0 | 2 |

These folds diagnose coverage under the frozen binary partition. They
were not selected for this assay. Four of five lack one category, making
within-fold ROC-AUC undefined there. Only nine inactive observations
are available, seven in one fold. **Recommend deferring a PAMPA-BBB model
on this intersection.** This is a design limitation, not a prespecified
numerical exclusion rule. No model was fitted or project label assigned.
An assay-wide cohort would require separate scope, identity checks,
holdout protections and validation approval.

### Reproduction

The [configuration](../config/pampa_audit.yaml) pins the summary,
description and [CSV](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1845228/CSV)
(52,715 bytes, SHA-256 `e9d9b0c471d2c05be0a5df58be0028b3dc389478474aea67784c8eb38a25a16f`).
Restore `$DATA/BBB_permeability/phase6-pampa-v1/` including `raw/`,
`http/` and `manifest.json`. From the project directory, with the frozen
development inputs and loopback MLflow service available:

```sh
snakemake logs/audit_assay.run --use-conda --cores 1 --allowed-rules fetch_assay link_assay audit_assay
```

Only first acquisition requires `PHASE6_ACQUIRE_SNAPSHOT=phase6-pampa-v1`.
The offline acquisition replay verified all three files. The
[MLflow coverage run](http://127.0.0.1:5000/#/experiments/3/runs/5ba5c565c36c47d6ac3b245ebea3bdca)
records input hashes, source receipt and both aggregate tables. It
supersedes `4e953aed0679459fa6316056607974cf` by adding phenotype,
qualifier and per-fold counts.

Independent review reproduced both tables, confirmed the snapshot hashes
and verified that all 410 non-exact links were masked. Synthetic checks
covered masking, equality at the boundary, lower bounds, conflicting
observations and rejection of inconsistent linkage counts. The audit
was accepted for descriptive use only.

## Before any further compound-level pilot

1. Choose one source version and a specific assay question. Confirm usage
   terms, including upstream records, before retrieving data. Preserve the
   original metadata, file checksum and access date locally.
2. Predeclare the mapping and exclusions. For a development-only pilot,
   match chemical identity before inspecting measurements. Keep ambiguous
   tested forms separate, mask unmatched outcomes and leave the binary
   holdout and transfer set sealed.
3. Trace each observation to its study, assay and experimental conditions.
   Distinguish repeated database records from independent experiments.
   Report support for measured positives, explicit tested negatives,
   unknowns and unresolved conflicts separately. Record censored results,
   failed controls and reasons for missingness.
4. Set feasibility minima and validation requirements with the user
   before using observed support to decide eligibility. Report structure,
   scaffold, component, study and fold counts. No published source total
   substitutes for this project-specific assessment.

Until that review, the number of eligible observations per target remains
unknown. No mechanism probabilities are available for inference.
