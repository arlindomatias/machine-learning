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
