# Scientific decisions

## 2026-12-18 — Phase 2 acquisition and linkage

The user approved proceeding with the five recommendations following independent
review. The orchestrator accepted phase 1. The approved scope is limited to
the following decisions from [protocol v2](protocol.md) (MLflow documentation
run `8ed7a28ea80a47f7b731461074023daa`):

1. Acquire `B3DB/B3DB_classification.tsv` at commit
   `75dab1cc607bb7a03f3de5c576cffd223e767844`. Exclude the separate 2025
   addition; establish counts from the actual file.
2. Keep A and B identifiable in the primary cohort. Reserve C exclusively
   for transfer evaluation after freezing the pipeline; D for conflict audit
   only. This separates known thresholds from unknown or disputed labels.
3. Preserve published binary classes. The target is agreement with the B3DB
   benchmark, not a direct measurement of human permeability. Represent
   aggregate labels separately from primary experimental observations.
4. Use PubChem only for CID, InChI, full InChIKey and stereo-aware SMILES.
   Check structural agreement. Quarantine ambiguous, discordant or unmatched
   records and retain original records and reasons to prevent false links.
5. Do not use intact `BBB_Martins` as independent validation because its
   sources overlap with B3DB.

These decisions govern the source manifest, compound and evidence tables,
linkage QC and dataset tracking. Other proposals in the draft remain open.

## 2026-12-18 — Phase 3 representation and cohort sensitivity

After independent phase 2B review, the user authorized proceeding with the
three recommendations and four initial feature sets. Preserve the phase 2
snapshot and implement these decisions as downstream views:

- Use strict A+B as the primary reference. For sensitivity only, add A+B
  records quarantined for unspecified stereochemistry when the source and
  unique PubChem candidate agree on the isomeric graph (including missing
  assignments) and InChI. Never fill in missing stereo. This tests coverage
  without assuming which stereoisomer was assayed.
- Quarantine source record 3926 in both views pending resolution of the
  name/structure conflict. Do not edit its original label.
- Group related forms and stereoisomers before splitting, retain individual
  reference tokens and flag cross-cohort connectivity. Reserve matched C for
  internal transfer only, with shared and unshared connectivity distinguished;
  exclude D. No split, fitting or test evaluation is authorized in this phase.
- Generate FS01 (selected physicochemical descriptors), FS04 (MACCS),
  FS05 (radius-2 Morgan, 2,048 bits) and FS07 (FS01 plus FS05). Track the
  representation parameters and lineage. Do not include labels, identifiers,
  curation flags or study metadata as predictors.

## 2026-12-18 — Phase 4 baseline protocol

The user authorized the proposed baseline comparison. Start with strict A+B.
Reserve approximately 20% by structural groups as an untouched final holdout.
Within development, compare five-fold scaffold-grouped CV (primary) against
five-fold grouped random CV (secondary). Keep related forms and identical
vectors across all four representations together, use identical assignments
across estimators and feature sets, and audit incomplete tautomer grouping.
Check feasibility and leakage before fitting. Do not use C or additional
expanded-cohort rows for baseline selection.

Compare prior-only DummyClassifier and ordinary and class-balanced logistic
regression. Fit preprocessing within each training fold. Compare out-of-fold
probabilities primarily by Brier score (lower is better); also report ROC-AUC,
average precision, MCC, F1, sensitivity, specificity, confusion matrices at
0.5 and calibration curves. BBB+ is the positive class. No holdout evaluation,
threshold optimization, final model selection, abstention policy or promotion
is authorized at this stage.

## 2026-12-19 — Calibration diagnostics

The user authorized analysis of frozen out-of-fold probabilities on the strict
development cohort for 16 nested procedures and eight logistic baselines.
Use reliability diagrams, expected calibration error, calibration intercept,
slope and offset, log loss and a Brier decomposition. The fitted diagnostic
coefficients are descriptive; do not apply them to the probabilities or
change thresholds, eligibility, splits or model selection.

## 2026-12-19 — Matched sensitivity analysis

The user authorized continuing with the strict versus expanded comparison.
Use the same strict development validation structures in each frozen scaffold
fold for SVM/FS05, Extra Trees/FS04, Random Forest/FS04 and logistic/FS07.
Only training pools may gain eligible expanded-only records. Keep C and the
final holdout out of fitting and scoring. Before training, audit related forms,
shared scaffolds and identical vectors across all four representations. Check
whether new records bridge frozen partitions and report eligible additions
per fold. Do not move the original validation rows to resolve a conflict.

## 2026-12-19 — Phase 5 nested comparison

The user authorized the proposed five-by-three nested validation protocol.
Compare Random Forest, Extra Trees, CPU XGBoost and SVM across the same four
representations, with phase 4 logistic regression as the fixed reference.
Use the frozen strict development scaffold folds, three grouped inner folds,
RandomizedSearchCV and negative Brier scoring (report positive Brier loss).
Fit preprocessing and any sigmoid or isotonic calibration using only training
data inside the relevant split. Keep uncertainty conditional on the frozen
development assignments. Exclude the final holdout, transfer and expanded-only
records. This comparison does not authorize final selection or test access.

## 2026-12-19 — Applicability and confidence diagnostics

The user authorized continuing with the proposed development-only diagnostics.
Assess whether errors vary with similarity to the corresponding training set
and with predicted confidence. Reuse the four strict scaffold-CV procedures
from the sensitivity comparison. Describe coverage and error without selecting
an abstention rule, changing predictions, refitting or opening the final test.

## 2026-12-19 — Exploratory abstention analysis

The user authorized proceeding with the proposed investigation of joint
similarity and confidence filters. Compare coverage by class, retained and
rejected errors, and variation across the five frozen development folds for
the same four strict procedures. Include single-filter and unfiltered controls.
This analysis does not adopt an operating point or select a model.

## 2026-12-19 — Predicted-class confidence minima

The user authorized exploring separate confidence minima for predicted BBB+
and BBB−. Cross the existing confidence grid for both predicted classes at
each existing similarity minimum. Use the same frozen strict development
predictions and verify the symmetric controls. Assess coverage gains alongside
additional correct and incorrect calls. No operating point is authorized.

## 2026-12-19 — Development interpretability

The user authorized interpretability and error analysis. Start with descriptive
physicochemical profiles of strict scaffold out-of-fold errors for the four
procedures and exact linear SHAP for logistic FS07. Reconstruct each frozen
logistic training fold only to recover its coefficients, requiring probability
parity before reporting. Do not retune, score the holdout or infer mechanisms.

## 2026-12-20 — Morgan bit interpretation

Continue the approved interpretability analysis on strict development data.
Audit folding collisions for every Morgan bit. For readability, show example
environments for the twelve bits with the largest mean absolute logistic
attribution. This display limit does not select features for model fitting.
Keep attribution at bit level, as multiple identifiers may activate one bit.

## 2026-12-20 — Nonlinear interpretation

The user approved SHAP for Extra Trees and Random Forest on MACCS, permutation
importance for the Morgan SVM, and comparison across procedures. Recover the
original per-fold settings from MLflow, without a new search. Require probability
parity on the frozen development rows before explanation. Tree SHAP explains
the forest probability before any sigmoid calibration. SVM importance uses
the change in calibrated Brier loss after shuffling one bit within each outer
validation fold. Compare ranks within a shared representation, not magnitudes
across scales. Do not select a threshold, change features or access the test.

## 2026-12-20 — Development candidate comparison

Consolidate the four reviewed strict procedures for a human decision.
Use the existing frozen scaffold predictions and paired component bootstrap
to show the direct Brier contrasts, including SVM versus Extra Trees.
The 0.5 cutoff is descriptive. No new fitting, operational abstention rule,
final model selection or test access is implied.

## 2026-12-20 — Primary binary model

The user chose to retain SVM / FS05 as the primary BBB classifier after
reviewing the four strict development procedures. This identifies the RBF
SVM with chiral radius-2, 2,048-bit Morgan fingerprints. The selection is
consistent with the primary Brier criterion (0.10920). Its paired difference
from Extra Trees was −0.00019 (exploratory 95% interval −0.00670 to +0.00635);
selection does not establish superiority. The other models are comparators.

Evidence: [development metrics](../results/model_comparison.tsv) and
[paired contrasts](../results/model_contrasts.tsv), independently reviewed.
This decision sets the primary model family and representation for subsequent
work. The five outer-fold models are not a final fitted artifact. Final
training and calibration settings, the operational threshold and abstention
policy require separate confirmation. No holdout access or registry promotion
is authorized by this decision.

## 2026-12-20 — Frozen binary training and operating policy

The user approved final development training of the strict SVM / FS05,
grouped hyperparameter optimization on all 1,832 development structures,
sigmoid calibration, a 0.5 decision threshold, no automatic abstention and
reporting confidence and chemical similarity alongside predictions. The
user also approved proceeding to phase 6 after the freeze is verified.

Use the existing three-draw C/gamma search, seed 5942 and three grouped
folds, with three grouped calibration folds inside training. Fit the selected
procedure on all strict development rows. The search score is not a new
generalization estimate. Predict BBB+ at p ≥ 0.5 and BBB− otherwise for valid
inputs. Report max(p, 1−p) and maximum training-set FS05 Tanimoto. Invalid
inputs are errors, not negative predictions. No promotion or test evaluation
is authorized. Preserve the 459 holdout structures for phase 7.

## 2026-12-20 — Phase 6 evidence feasibility

Following independent acceptance of the binary freeze, the user resumed
phase 6. Begin with a descriptive inventory of the frozen strict development
records. Count aggregate logBB fields separately from individual measurements.
Characterize structural support and reference coverage, not assay eligibility.
The existing binary folds are diagnostic strata, not a regression validation
decision. No new source, mechanism label, eligibility threshold or fit is
approved by this inventory.

## 2026-12-20 — B3DB numerical file audit

The user authorized acquiring `B3DB/B3DB_regression.tsv` at the existing
B3DB pin, reconciling identities with the strict development set and
auditing overlap, reported logBB values, references and inconsistencies.
Keep the numerical snapshot separate from the frozen phase 2 inputs.
Inspect outcomes only for unambiguous development matches. Do not infer
assay comparability, change the binary model, open the holdout or fit a
regression. Primary document acquisition and new endpoints remain pending.

## 2026-12-20 — Literature tracing

The user authorized continuing with the bibliographic investigation of
the 34 reference codes and the original experimental conditions. Trace
species, brain and comparator matrices, timing, aggregation and repeated
sources where documented. This is a feasibility audit only. Citation
frequency does not establish eligibility or experimental independence.

## 2026-12-20 — R47 record-level tracing

The user authorized tracing the 55 exact development structures with R47
as their sole B3DB citation to the supplement and original studies. Check
identity, species, sampling, total vs unbound exposure, comparator matrix
and possible duplicate experiments. Preserve unresolved cases. This audit
does not authorize changes to eligibility, regression fitting or test access.

## 2026-12-20 — Defer experimental logBB and screen transport evidence

After the R47 review, the user approved proceeding with the recommended
deferral of experimental logBB regression. No comparable set of primary
observations could be tied to the development records. A future benchmark
of the published B3DB aggregates remains a separate, unapproved question.

Proceed with published aggregate counts, methods and access conditions
for passive permeability, uptake and efflux. This step does not select a
mechanism taxonomy, authorize new compound-level datasets or change
eligibility, validation, the frozen binary model or test access.

## 2026-12-20 — Local NCATS PAMPA-BBB audit

The user authorized acquisition and descriptive auditing of PubChem
AID 1845228. Freeze the deposit locally, reconcile identifiers across the
whole file and restrict individual measurement checks to unambiguous
strict development matches. Examine duplicates, conflicts and coverage.
Do not resolve ambiguous identities or assign classes, use other assays,
train models, change the benchmark population or inspect the sealed test.

## 2026-12-20 — Assay-wide feasibility audit authorized for later

The user approved expanding the descriptive PAMPA-BBB audit to the frozen
AID 1845228 deposit (438 SIDs, 437 CIDs) and requested a pause before
starting it. The 28 exact development matches provide limited fold support.
On resumption, assess overlap and protect the binary holdout before
examining additional assay results. Preserve the original restricted audit.
The authorization covers feasibility only. It does not approve training,
new labeling or validation rules, binary test evaluation or redistribution.

## 2026-12-21 — Identity confirmation and holdout protection

The user approved the proposed identity-only next step following the preliminary
overlap diagnosis: confirm the 369 CIDs absent from the frozen PubChem cache,
perform bounded symmetric tautomer processing, block components connected to
the binary holdout and unresolved cases, and obtain independent review before
accessing additional assay outcomes.

Use a separate acquisition snapshot and preserve the accepted 28-match audit.
Record acquisition provenance, checksums, processing bounds and unresolved
identities. Structural overlap is a conservative access-protection criterion,
not confirmation that two assay observations are identical. Preserve deposited
structures and the frozen binary split and model. If incomplete processing on
the holdout side prevents establishing isolation, keep outcome access closed.
This approval does not authorize model fitting, new endpoint labels, binary
test evaluation or redistribution of compound-level records.

## 2026-12-21 — Defer expanded PAMPA outcome audit

After independent acceptance of the identity-only gate and its workflow
isolation correction, the user approved deferring the expanded PAMPA-BBB
outcome audit and retaining the accepted 28-development-match audit.

All 438 deposited SIDs were identity-confirmed, but unresolved reference
tautomer enumeration prevents clearance under the approved protection policy.
The candidate file remains empty and outcome access remains disabled. Preserve
the identity snapshot and review evidence for possible future reassessment.
This decision does not authorize relaxing the protection policy, additional
outcome access, model fitting, binary holdout evaluation or registry promotion.

## 2026-12-21 — Bounded ABCB1 source review

The user approved continuing with an ABCB1/P-glycoprotein review starting from
Metrabase, limited to access, licensing, provenance and assay types. The output
is a proposed pilot for subsequent approval, not an adopted endpoint or cohort.
Check published documentation and aggregate source metadata only. Individual
compound outcomes, new record-level acquisition, training and holdout evaluation
remain outside this scope. Preserve the deferred PAMPA and logBB decisions.

### Documentary review acceptance

The orchestrator accepted the reviewed documentation on 2026-12-21.
Final wording distinguishes published descriptions from uninspected ABCB1 records.
Missing BBB fields refer specifically to the supplement schema.
See `abcb1_feasibility.md` for evidence and unresolved limitations.
Deferral or bounded primary-provenance recovery awaits the user's decision.
Counting `action_type` values requires separately authorized outcome access.

### Bounded provenance search authorization

The user authorized the limited search on 2026-12-21.
Exact approval: "autorizar busca limitada".
Search existing Metrabase documentation, archives and institutional repository listings.
Trace the cited upstream sources through publication metadata.
Inspect methods describing assays, species, controls and transport direction.
Record access routes, source versions, rights and remaining provenance gaps.
Limit discovery to ten sources and two archive services.
Stop when these limits exhaust the available documentary evidence.
Do not acquire database dumps or compound-level records.
Do not inspect assay outcomes or supplement data rows.
Do not contact authors or change endpoint eligibility rules.
Deliver a bounded recovery recommendation for independent review.
Additional acquisition requires a separate user decision.

### Bounded search acceptance

Independent review confirmed the principal documentary findings on 2026-12-21.
The orchestrator accepted the corrected report.
Archived listings advertise v1.1 and retain v1.0 links.
The manual is indexed; its contents remain unverified.
Arquivo.pt results were not independently reproduced.
Review extraction incidentally displayed results and example passages.
Those passages did not support the conclusions.
See `abcb1_provenance_search.md` for the verification limits.
The manual and two-paper methods pass remains a proposal.
This acceptance does not authorize that additional work.

### Manual and methods pass authorization

The user approved the proposed pass on 2026-12-21.
Exact approval: "sim".
Inspect the archived manual's contents, schema and field definitions.
Check edition and rights; record unresolved terms explicitly.
Inspect methods from Szakács and Chen only.
Their identifiers are recorded in `abcb1_provenance_search.md`.
Extract species, assay host, controls, concentration design and direction.
Require documented linkage before attributing protocols to Metrabase.
Filter document sections before displaying extracted text.
Stop at compound examples, outcome tables or inaccessible methods.
Temporary documentary retrieval is allowed for this inspection.
Do not acquire datasets, database dumps or supplement records.
Do not infer endpoint eligibility from these documentary findings.
Further recovery and record access require separate approval.

### Manual and methods pass acceptance

The orchestrator accepted this pass after independent review.
The manual edition and v1.0 schema were independently confirmed.
Manual hashes, field definitions and rights statements also matched.
`published_label` was unpopulated for externally linked database records.
The primary methods and import crosswalk remain unverified.
Historical blocked-response hashes were not independently reproduced.
The authorized three-work documentary pass is now closed.
See `abcb1_manual_methods.md` for evidence and verification limits.
Deferring ABCB1 as a target still requires user approval.

### ABCB1 modelling deferral

The user approved deferring ABCB1 modelling on 2026-12-21.
Exact approval: "sim", answering the target-deferral request.
Primary methods and citation-to-import links remain unverified.
Schema documentation alone cannot establish usable experimental evidence.
Preserve the accepted source, provenance and manual reviews.
Reopening requires new evidence and a separate scope decision.
No ABCB1 labels or model are adopted.
This decision does not close phase 6.
Phase 7 evaluation remains unauthorized.

### Project progress report

The user requested an HTML report on 2026-12-21.
Use the supplied `omics-analyses/scripts/html_report.py` implementation.
Consolidate existing accepted results, figures, decisions and limitations.
Include software information and reproducible report-generation instructions.
This is a progress report from existing artifacts.
It does not authorize model fitting or holdout evaluation.
It does not establish phase 8 completion.

### Descriptive baselines after the repository audit

The user approved stages 1 and 2 of the audit remediation plan on 2026-12-28.
Stage 1 changed report wording only; stage 2 adds descriptive numbers.
Finding SCI-101: no reference point sat between class prevalence and a fitted model.
The new `single_descriptor_baseline` rule scores each FS01 descriptor raw, with no fitting.
TPSA alone reaches ROC-AUC 0.7891 against 0.8287 for the selected SVM on FS05.
It uses the frozen development partition only; the holdout is untouched.
Nothing was fitted, selected, tuned or promoted, and `strict-svm-fs05-v1` was not refitted.
No released table, figure or metric changed.
This decision does not reopen selection and does not authorize phase 7.

### Figure legibility after the repository audit

The user approved stage 5 of the audit remediation plan on 2026-12-28.
Stage 5 changes how existing results are drawn and nothing else.
Finding VIS-102: circle area carried bin size with no size legend and no counts.
`plots/reliability.png` now carries three reference circles at 10, 100 and 1,000 structures.
Finding VIS-103: both interpretation figures named features by bare index.
`plots/importance_ranks.png` now prints the MACCS definition beside each key.
Morgan rows carry the number of distinct substructures folded into the bit.
`plots/morgan_collisions.png` labels each bit with its most common folded fragment.
Every label comes from `results/maccs_dictionary.tsv` or `results/morgan_environments.tsv`.
Rerunning the figures replays nine frozen rules, one invocation each, as the guards require.
Acceptance: every `results/*.tsv` stays byte-identical, and all of them did.
Nothing was fitted, selected, tuned or promoted, and `strict-svm-fs05-v1` was not refitted.
The holdout was not touched and no metric changed.
