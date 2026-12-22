# Blood–brain barrier permeability

Predicts the published B3DB BBB+/BBB− benchmark label from small-molecule structure.
PubChem verifies structure identity, not the experimental label.
A benchmark probability does not measure human brain exposure.
Transport mechanisms are separate future targets and require adequate experimental evidence.

## Status

Phase 5 complete. Phase 6 open. Phase 7 evaluation unauthorized.

- Primary model: RBF SVM with FS05 chiral Morgan fingerprints (2,048 bits), selected on 2026-12-20.
- Frozen estimator strict-svm-fs05-v1 fitted once on 1,832 strict development structures.
- Sigmoid calibration, BBB+ at p >= 0.5, no automatic abstention.
- 459-structure holdout sealed. No holdout evaluation.
- Experimental logBB regression deferred.
- Expanded PAMPA-BBB outcome audit deferred.
- ABCB1 modelling deferred.

## Primary binary model

Fitting selected C = 1 and gamma = 0.01 over three grouped validation folds.
Each candidate used three grouped calibration folds within training.
The RBF estimator was refitted on all development rows with sigmoid calibration from grouped out-of-fold scores.

Out-of-fold results for the 1,832 strict development structures (1,473 BBB+ and 359 BBB−), threshold 0.5, no abstention:

| Procedure | Brier ↓ | Log loss ↓ | ROC-AUC ↑ | Sensitivity | Specificity | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| SVM / FS05 | 0.1092 | 0.3566 | 0.8287 | 97.9% | 33.1% | 240 | 31 |
| Extra Trees / FS04 | 0.1094 | 0.3508 | 0.8476 | 98.2% | 29.8% | 252 | 27 |
| Random Forest / FS04 | 0.1108 | 0.3680 | 0.8431 | 97.0% | 34.3% | 236 | 44 |
| Logistic / FS07 | 0.1213 | 0.4338 | 0.8287 | 94.7% | 41.2% | 211 | 78 |

The Brier difference between SVM and Extra Trees is −0.0002, with paired 95% interval −0.0067 to +0.0064.
Intervals including zero do not establish superiority or equivalence.
All intervals comparing a nonlinear procedure with logistic regression were below zero.
These are exploratory intervals on fixed development predictions; they omit refitting and selection uncertainty.

SVM produced 240 false positives and 31 false negatives.
Lowest Brier does not imply clinical utility.

## Cohorts and selection

The pinned B3DB base classification file at commit 75dab1cc607bb7a03f3de5c576cffd223e767844 contained 7,807 records.
Groups A and B supply benchmark labels.
Group C is reserved for internal transfer.
Group D is audit only.
PubChem cross-checked identity using CIDs and structure identifiers.
Unmatched, ambiguous or discordant records were quarantined.

Initial A+B identity linkage, before downstream exclusions:

| Published class | Published | Matched | Retained |
|---|---:|---:|---:|
| BBB+ | 3,416 | 1,842 | 53.92% |
| BBB− | 1,263 | 450 | 35.63% |

BBB+ prevalence rose from 73.0% before linkage to 80.4% after linkage.
Missing identifier matches explain more differential retention than incomplete stereo.
Class weighting cannot recover missing chemistry.

Approved cohorts:

| Cohort | Structures | Role |
|---|---:|---|
| Strict primary | 1,832 | Development and model selection |
| Expanded sensitivity | 3,847 | Sensitivity analysis only |
| Internal transfer (C) | 1,395 | Reserved transfer cohort |
| Holdout | 459 | Sealed, no evaluation |

The strict cohort has 987 structural components.
Record 3926 is quarantined in both views because its name conflicts with its structure.
Neither cohort imputes a stereoisomer.
Group C shares connectivity and citations with A+B and is not external validation.

## Molecular features

The derived cohorts share a 5,242-row index.
Four representations share this index.
Use the membership table to select the intended population.

| Representation | Columns | Distinct vectors |
|---|---:|---:|
| FS01: physicochemical descriptors | 12 | 3,229 |
| FS04: MACCS keys | 167 | 3,086 |
| FS05: chiral Morgan, radius 2 | 2,048 | 5,165 |
| FS07: FS01 plus FS05 | 2,060 | 5,177 |

Different structures can share identical feature vectors.
Model inputs exclude outcomes, source metadata and PubChem assay properties.

## Validation

Five scaffold-grouped folds supplied primary development estimates.
Groups keep related forms and identical vectors together across all representations.
Secondary grouped random folds can share scaffolds.
Neither scheme establishes independence by study.

Baseline scaffold out-of-fold metrics:

| Baseline | Brier ↓ | ROC-AUC | Average precision | Sensitivity | Specificity |
|---|---:|---:|---:|---:|---:|
| Training-fold prevalence | 0.1576 | 0.499 | 0.804 | 100.0% | 0.0% |
| Logistic, FS01 | 0.1248 | 0.784 | 0.928 | 97.1% | 26.5% |
| Logistic, FS04 | 0.1260 | 0.803 | 0.938 | 94.0% | 36.5% |
| Logistic, FS05 | 0.1250 | 0.812 | 0.938 | 95.0% | 37.3% |
| Logistic, FS07 | 0.1213 | 0.829 | 0.947 | 94.7% | 41.2% |
| Class-balanced logistic, FS07 | 0.1272 | 0.828 | 0.946 | 91.0% | 50.7% |

Nested validation compared 16 algorithm and representation combinations with grouped hyperparameter and calibration search:

| Procedure | Brier ↓ | ROC-AUC | Sensitivity | Specificity |
|---|---:|---:|---:|---:|
| Logistic regression, FS07 (reference) | 0.1213 | 0.829 | 94.7% | 41.2% |
| SVM, FS05 | 0.1092 | 0.829 | 97.9% | 33.1% |
| Extra Trees, FS04 | 0.1094 | 0.848 | 98.2% | 29.8% |
| Random Forest, FS07 | 0.1105 | 0.830 | 98.2% | 31.5% |
| XGBoost, FS07 | 0.1175 | 0.820 | 97.7% | 26.5% |

None of the 16 candidates matched reference specificity at the 0.5 cutoff.

## Diagnostics

- Calibration: Extra Trees FS04 had lowest log loss. Random Forest FS04 had lowest ten-bin expected calibration error. ECE depends on bin count.
- Training expansion: adding eligible structures per fold lowered observed Brier only for logistic regression. All four paired intervals included zero.
- Applicability: median similarity to nearest training structure was 0.419. Only 41 structures fell below 0.20. Confidence filtering retained 1,453 structures but only 215 of 359 negatives at confidence >= 0.80.
- Abstention: rejected predictions had higher error than retained predictions in all 100 pooled combinations. No automatic abstention rule was adopted.
- Interpretation: logistic SHAP ranks heavy atom count, hydrogen bond donors and calculated logP highly. All twelve leading Morgan bits represented multiple sparse identifiers. Forests shared eight of ten leading MACCS keys.

These diagnostics describe the development cohort.
They do not establish an operating point, threshold or causal feature.

## Phase 6 evidence and deferrals

| Endpoint | Finding | Decision |
|---|---|---|
| Experimental logBB | 484 of 1,832 structures have a numeric aggregate. 471 match the pinned numerical file exactly. Individual assay conditions unresolved. | Deferred 2026-12-20. Benchmarking published aggregates requires separate decision. |
| PAMPA-BBB | NCATS AID 1845228 is an artificial-membrane subset. 28 exact development matches of 1,832. | Deferred expanded audit 2026-12-21. Identity-only gate confirmed all 438 SIDs against 437 CIDs. Six assay SIDs, nine development structures and four holdout structures have incomplete tautomer enumeration. The gate cleared zero candidates. Outcome access remains disabled. |
| ABCB1 | Metrabase v1.0 manual confirms schema. Primary methods and citation-to-import links unverified. | Deferred 2026-12-21. No labels or model adopted. |

## Limitations

- B3DB labels aggregate heterogeneous experimental contexts.
- Linkage and class imbalance limit transportability.
- Shared references limit claims of study-level independence.
- Some tautomeric relationships remain unresolved.
- Development rankings are conditional on the studied cohort and procedures.
- Calibration cannot establish probability of human brain exposure.
- Specificity at 0.5 is low for all procedures.

## Reproduction

Work from `BBB_permeability/` with Snakemake 9 and Conda.
Set `DATA` to the local dataset root.
Use the `genomic-variants` environment (Snakemake 9.24.0).

```sh
conda activate genomic-variants
cd BBB_permeability
snakemake -n --use-conda --conda-frontend conda --cores 1
snakemake --use-conda --conda-frontend conda --cores 1
```

`mamba` is not on PATH here, so `--conda-frontend conda` is required.
On frozen inputs the dry run reports nothing to be done.

Start the local MLflow server first, following `reports/tracking.md`.
Git contains aggregate results and manifests, not raw responses, row-level exports or the local tracking database.
Record-level tables `data/compounds.tsv` and `data/evidence.tsv` stay local pending redistribution review.

Restore frozen snapshots before rerunning workflows that declare them as inputs.
Do not refit `strict-svm-fs05-v1`.

## Report

Render the self-contained progress report from accepted aggregates:

```sh
snakemake reports/report.html --use-conda --conda-frontend conda --cores 1 \
  --rerun-triggers mtime --allowed-rules report --forcerun report
```

The `report` rule sits outside `rule all` because the `onstart` guard rejects any plan
that combines it with another rule.
This writes `reports/report.html`, `reports/report_inputs.tsv` and `reports/session_info.txt`.
It opens offline.
External links are citations only.
No model, prediction file, compound table or holdout manifest is opened.

MLflow links in this document point to the local loopback server `http://127.0.0.1:5000`.
They work only when the server is running.

## Data availability and rights

Aggregate results and manifests are versioned under Git.
Raw inputs, record-level exports and local tracking artifacts live under `$DATA/BBB_permeability/` and are not versioned.
Public access does not establish reuse rights.
Review `reports/source_audit.md` for release details, license scope and attribution.
NCATS PAMPA-BBB metadata rights remain unresolved; verify contributor terms before any local record audit.

## Documentation index

Source and curation:
- `reports/protocol.md`: phase 1 proposal and decision gates
- `reports/source_audit.md`: source eligibility and release details
- `reports/dataset_tracking.md`: MLflow dataset tracking
- `reports/linkage.md`: B3DB-PubChem linkage and snapshot instructions
- `reports/selection_audit.md`: cohort selection and retention rules
- `reports/features.md`: feature sets and cohort membership
- `reports/feature_tracking.md`: representation lineage

Modeling:
- `reports/validation.md`: split design and leakage control
- `reports/nested_validation.md`: nested comparison protocol
- `reports/calibration.md`: calibration diagnostics
- `reports/expansion.md`: matched training expansion
- `reports/applicability.md`: similarity, confidence and abstention
- `reports/interpretation.md`: SHAP and permutation limits
- `reports/decisions.md`: decision and session log

Phase 6 evidence:
- `reports/phase6_feasibility.md`: logBB feasibility and deferral
- `reports/r47_trace.md`: R47 supplement trace
- `reports/transport_feasibility.md`: transport evidence questions
- `reports/pampa_overlap_gate.md`: PAMPA identity and holdout gate
- `reports/pampa_rights.md`: PAMPA access and attribution
- `reports/passive_screen.md`: broader passive permeability screen
- `reports/abcb1_feasibility.md`: ABCB1 feasibility and deferral
- `reports/abcb1_provenance_search.md`: ABCB1 provenance search
- `reports/abcb1_manual_methods.md`: ABCB1 manual methods review

Results:
- `results/model_comparison.tsv`: shortlist metrics
- `results/model_contrasts.tsv`: paired contrasts
- `results/nested_comparison.tsv`: nested grid
- `results/binary_freeze.tsv`: frozen model manifest
- `results/pampa_coverage.tsv`: PAMPA audit
- `results/evidence_inventory.tsv`: phase 6 inventory

Citations:
- Meng et al. (2021). B3DB, a curated BBB permeability dataset. https://doi.org/10.1038/s41597-021-01069-5
- PubChem structure identity checks. https://pubchem.ncbi.nlm.nih.gov/
- Radchenko et al. (2020). Brain distribution dataset underlying R47. https://doi.org/10.3390/molecules25245901
- Kato et al. PAMPA-BBB study. https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/
- NCATS PAMPA-BBB deposit. https://pubchem.ncbi.nlm.nih.gov/bioassay/1845228
- Mak et al. (2015). Metrabase. https://doi.org/10.1186/s13321-015-0083-5

## Suggested improvements

- Add a lightweight test that validates local README links and key numbers against frozen TSVs.
- Include every configuration and lock used by results in the report manifest.
- Close Phase 6 with a formal decision record.
- Define the Phase 7 protocol before opening the sealed holdout.
- Decide whether specificity of 33.1% at 0.5 is acceptable.
- Add a model card and inference contract for `strict-svm-fs05-v1`.

This is a progress report, not a clinical tool.
Benchmark labels do not measure human brain exposure.
