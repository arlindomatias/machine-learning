# Blood–brain barrier permeability

Predicts the published B3DB BBB+/BBB− label from small-molecule structure.
The probability refers to the benchmark label, not to human brain exposure.
This is research in progress, not a clinical tool.

## Status

Phase 5 complete. Phase 6 open. Phase 7 evaluation not authorized.

- Primary model: RBF SVM with chiral Morgan fingerprints (FS05), frozen as `strict-svm-fs05-v1`.
- Trained on 1,832 structures, with sigmoid calibration. BBB+ at p >= 0.5, no automatic abstention.
- A 459-structure holdout is sealed and has never been evaluated.
- Deferred: experimental logBB, expanded PAMPA-BBB outcome audit and ABCB1 modelling.

Full report: [`reports/report.html`](reports/report.html).

## Results

Out-of-fold results on the development set (1,473 BBB+ and 359 BBB−), with five scaffold-grouped folds and threshold 0.5:

| Procedure | Brier ↓ | ROC-AUC ↑ | Sensitivity | Specificity |
|---|---:|---:|---:|---:|
| **SVM / FS05** | 0.1092 | 0.829 | 97.9% | 33.1% |
| Extra Trees / FS04 | 0.1094 | 0.848 | 98.2% | 29.8% |
| Random Forest / FS04 | 0.1108 | 0.843 | 97.0% | 34.3% |
| Logistic / FS07 (reference) | 0.1213 | 0.829 | 94.7% | 41.2% |
| Training-fold prevalence | 0.1576 | 0.499 | 100.0% | 0.0% |

- SVM and Extra Trees are not distinguishable: Brier difference −0.0002, 95% interval −0.0067 to +0.0064.
- Specificity is low for every procedure. The SVM made 240 false positives and 31 false negatives.
- Intervals are exploratory. They omit refitting and selection uncertainty.
- **One descriptor, unfitted, reaches ROC-AUC 0.7891.** TPSA used raw as a score, with nothing
  fitted and no threshold, on the same 1,832 development structures. The selected SVM reaches
  0.8287 and the best of the 16 candidates 0.8476. Added on 2026-12-28 after a repository
  audit; descriptive, fits nothing and changed no released result.
- The ranking above is by Brier loss, which mixes discrimination and calibration. On ROC-AUC
  alone the selected SVM is fourth of the 16 candidates.

All 16 nested candidates: `results/nested_comparison.tsv`. Baselines: `results/baseline_summary.tsv`.
Single descriptors: `results/descriptor_baselines.tsv`.

## Data

Labels come from the B3DB classification file at commit `75dab1cc607bb7a03f3de5c576cffd223e767844` (7,807 records).
PubChem verifies structure identity, not the label.
Unmatched, ambiguous or discordant records are quarantined.

| Cohort | Structures | Role |
|---|---:|---|
| Strict development | 1,832 | Training and model selection |
| Holdout | 459 | Sealed |
| Expanded | 3,847 | Sensitivity analysis only |
| Group C | 1,395 | Reserved for internal transfer, not external validation |

Feature sets: FS01 physicochemical descriptors (12), FS04 MACCS keys (167), FS05 chiral Morgan radius 2 (2,048), FS07 = FS01 + FS05 (2,060).

## Limitations

- B3DB labels mix different experimental contexts.
- Linkage kept 53.9% of BBB+ but only 35.6% of BBB− records. This raised BBB+ prevalence from 73.0% to 80.4%.
- Shared references and unresolved tautomers limit claims of independence.
- Rankings apply only to this cohort and these procedures.

## How to run

Needs Conda, Snakemake 9 and `DATA` set to the local dataset root.
Start the MLflow server first, following `reports/tracking.md`.

```sh
conda activate genomic-variants
cd BBB_permeability
snakemake -n --use-conda --conda-frontend conda --cores 1
snakemake --use-conda --conda-frontend conda --cores 1
```

On frozen inputs the dry run reports nothing to be done.
Do not refit `strict-svm-fs05-v1`.

A fresh clone cannot run the full workflow.
Later steps need the frozen snapshots and the original MLflow runs, and neither is in Git.

Render the report alone, because the workflow rejects it combined with other rules:

```sh
snakemake reports/report.html --use-conda --conda-frontend conda --cores 1 \
  --rerun-triggers mtime --allowed-rules report --forcerun report
```

## Data availability

Git holds aggregate results and manifests.
Raw inputs, record-level tables and MLflow data stay local, pending redistribution review.
Public access does not establish reuse rights. See `reports/source_audit.md`.
NCATS PAMPA-BBB rights remain unresolved. See `reports/pampa_rights.md`.

## Documentation

All documents are in `reports/`.

| Topic | Files |
|---|---|
| Decisions and history | `decisions.md`, `history.md` |
| Sources and curation | `protocol.md`, `source_audit.md`, `linkage.md`, `selection_audit.md`, `features.md` |
| Modelling | `validation.md`, `nested_validation.md`, `calibration.md`, `expansion.md`, `applicability.md`, `interpretation.md` |
| Phase 6: logBB | `phase6_feasibility.md`, `r47_trace.md` |
| Phase 6: transport and PAMPA | `transport_feasibility.md`, `passive_screen.md`, `pampa_overlap_gate.md`, `pampa_rights.md` |
| Phase 6: ABCB1 | `abcb1_feasibility.md`, `abcb1_provenance_search.md`, `abcb1_manual_methods.md` |
| MLflow | `tracking.md`, `dataset_tracking.md`, `feature_tracking.md`, `baseline_tracking.md` |

## References

- Meng et al. (2021), B3DB. https://doi.org/10.1038/s41597-021-01069-5
- PubChem. https://pubchem.ncbi.nlm.nih.gov/
- Radchenko et al. (2020), source of R47. https://doi.org/10.3390/molecules25245901
- Kato et al., PAMPA-BBB. https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/
- NCATS PAMPA-BBB deposit. https://pubchem.ncbi.nlm.nih.gov/bioassay/1845228
- Mak et al. (2015), Metrabase. https://doi.org/10.1186/s13321-015-0083-5
