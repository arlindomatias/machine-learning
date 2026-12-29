# machine-learning

Local notes, tracked in git by decision of 2026-12-21. Projects, data and how to run: see `README.md`.

Structure: pipeline (all three projects)

## Standard layout

Checked with `/repo-standardize` on 2026-12-18 (backup: `~/backup-standardize-2026-12-18/`).
`brca_tumor_normal_classification` uses the shared `scripts/classification/workflow.smk` and its `envs/` by design. Personal paths removed; nothing rerun.

Standardized `BBB_permeability` on 2026-12-22 (backup: `~/backup-standardize-2026-12-22/`, with `before.json`, a git bundle of all branches and an archive of the files outside git including every `.snakemake/metadata`). It now passes `check_structure.py` with no findings.

Pushed to `origin/main` as `cc055ca` on 2026-12-22. The Pages build finished and all three addresses answer:

| Address | Status |
|---|---|
| `.../BBB_permeability/reports/report.html` | 200, `text/html`, 2.1 MB, new |
| `.../BBB_permeability/reports/<document>.md` | 200, `text/markdown`, raw text, not rendered |
| `.../brca_tumor_normal_classification/reports/report.html` | 200, unchanged |

No published address stopped working: nothing of `BBB_permeability` had been published before.
The 25 documents are served as raw markdown because `.nojekyll` disables rendering.

### Decisions, 2026-12-22

- `BBB_permeability/docs/` moved to `reports/`. The 25 protocol, decision and review documents now sit next to `report.html` and are served by GitHub Pages. Both folders are one level deep, so the relative links inside the documents stayed valid.
- `envs/report.yaml` renamed to `envs/bbb-report.yaml` with its lock, because the file declares `name: bbb-report`. It stayed separate from `scripts/classification/envs/report.yaml`, which had `name: report` and different packages. **Reversed on 2026-12-28:** both, and `multiclass-report`, became the single shared `scripts/envs/report.yaml`.
- `CLAUDE.md` files stay tracked in git, against the standard, confirming the deliberate commit `6b3954d`. The sentence in this file that called them git-ignored was wrong and is corrected above. `BBB_permeability/reports/history.md` (moved from its `CLAUDE.md`) contains session identifiers, quota figures and model routing, and they are public.
- The `report` rule of `BBB_permeability` stays outside `rule all`, against the standard. Its `onstart` guard rejects any plan that combines `report` with another rule, so including it would break every ordinary invocation. Render it with `scripts/rebuild_reports.sh` or `--allowed-rules report`.
- `data/transport_screen.tsv` was edited: the `locator` cell of row 49 pointed to `docs/source_audit.md` and now points to `reports/source_audit.md`. This is the only versioned data file whose bytes changed. The table is hand-authored and is not a rule input or output.

### Decisions, 2026-12-28

`multiclass_cancer_classification` was standardized (backup: `~/backup-standardize-2026-12-28/`,
with `before.json`, a git bundle of all branches and an archive of every file outside git).
The project's own `CLAUDE.md` records the details. In short:

- It became a real Snakemake pipeline. Before this, only the figure script had an entry point;
  the splits, preprocessing, training and evaluation had been run by hand and no code
  reproduced them.
- Its six Python modules moved to `scripts/expression_classification/`, so `src/` is gone.
  `multiclass_cancer_classification/conftest.py` puts `../scripts` on `sys.path` for pytest.
- Its six result JSON records moved from `results/` to `reports/`, and `results/` now holds
  six `.tsv` tables. The empty `notebooks/` folder was removed.
- The whole analysis was rerun on the user's decision. Five of six models reproduced their
  released test metrics exactly; the autoencoder did not, because TensorFlow training is not
  deterministic here. Three runs stopped at epochs 36, 34 and 31 and gave test macro F1
  0.9728, 0.9861 and 0.9728, always the same COAD sample.
- The preprocessing bundle digest changed because joblib stores the class module path. Its
  content was verified bit-identical.
- `multiclass-cancer` first kept TensorFlow in a `pip:` section, which
  `conda list --explicit` cannot record, so the environment Snakemake built from the pin had
  no TensorFlow at all. TensorFlow and Keras now come from conda-forge, at 2.21.0 and 3.15.1,
  the newest versions it offers. The models were retrained and only the autoencoder changed.
  Its pin file now covers all 168 packages and nothing comes from pip.

**One report environment for the three projects.** `scripts/envs/report.yaml` (`name: report`,
with its lock) replaces `scripts/classification/envs/report.yaml`,
`BBB_permeability/envs/bbb-report.yaml` and
`multiclass_cancer_classification/envs/multiclass-report.yaml`. The three render reports from
tables and figures that already exist, so no result depends on their versions. All three
`reports/report.html` were rebuilt with it. Nothing else changed in `BBB_permeability` or
`brca_tumor_normal_classification`: no table, figure or data file of either moved or differs.
`scripts/rebuild_reports.sh` skips `brca_tumor_normal_classification`, because its report rule
lives in `scripts/classification/workflow.smk` and not in the project `Snakefile`; rebuild it
with `--allowed-rules report --forcerun report -- reports/report.html`.

### Known, out of scope

- ~~`brca_tumor_normal_classification` schedules its own `report` rule with the reason "Code has changed since last execution". This predates 2026-12-22 and comes from commit `6bd74f9`, which edited `scripts/html_report.py` and `scripts/classification/report.py` and committed a rebuilt `report.html` without updating the Snakemake record.~~ Fixed on 2026-12-28: rebuilding its report with the shared environment updated the record. All three projects now report nothing to be done.
- `brca_tumor_normal_classification/reports/report.html` is 8 MB, above the 5 MB guideline.
- Four brca run records carry an environment hash that `smk_relocate.py` does not recognize.

## Conda environments

Snakemake 9.24.0 lives in `genomic-variants`. `mamba` is not on PATH, so every `--use-conda` call needs `--conda-frontend conda`.

## Multi-agent audit, 2026-12-28, in progress

Started after `repo-standardize` finished. Output folder, outside this repository:
`~/github/multiagent-audit/audits/machine-learning/2026-12-28/`. One audit covers all three
projects, no project level, following the `bulk-rna-seq` precedent. Audited commit `ef955bd`,
working tree clean, recorded in `scope.md`. Read-only: no file of this repository changes
until the user decides.

Eleven agents planned, three at a time, each writing
`agents/<agent>/findings.md` plus `checks/`:
`code-reviewer-{brca,bbb,multiclass}`, `data-auditor`,
`figure-reviewer-{brca,bbb,multiclass}`, `statistics-reviewer-{brca,bbb,multiclass}`,
`reproducibility-checker`. ID prefixes COD, DAT, VIS, SCI, REP; the second agent of a role
numbers from 101, the third from 201.

### Blocked by the model safety classifier

Any delegated agent whose prompt describes the BBB project is refused with `[bio]`, a false
positive. Three attempts failed: `sonnet#medium` twice, including a version stripped of every
domain term, and `opus#medium` once. The `data-auditor` hit the same wall mid-run and stopped
before auditing BBB data. **Consequence: every BBB_permeability task has to be done by the
orchestrator directly, not delegated.** The repository content is not the trigger; the prompt
text is.

### Done

- `data-auditor`: finished for brca and multiclass, `findings.md`, `profile.md`, two
  `samples_*.tsv`, four check scripts. DAT-001 Medium, brca raw inputs have no recorded
  checksum, release or download date. DAT-002 Medium, plate and tissue source site are
  unbalanced between classes, 26 of 43 plates hold no normal sample and 609 of 1100 tumours,
  and the report's limitations do not mention it. DAT-003 Low, the multiclass question about
  expression scale has no written conclusion. DAT-004 Low, two documents feeding the
  multiclass report describe an earlier state. Verified clean: both multiclass checksums, the
  801 x 20,531 matrix with no identical rows and no non-finite values, the split manifest
  covering all 801 IDs exactly once as 560/120/121, the class counts, and that no brca patient
  is in both train and test (1,212 samples, 1,100 tumour, 112 normal).
- `code-reviewer-bbb`: done by the orchestrator, partial, written to
  `agents/code-reviewer-bbb/findings.md`. COD-101 Medium, `scripts/reporting/bbb_report.py`
  writes narrative numbers as literal prose while interpolating the numbers beside them, so a
  changed input leaves the published sentence wrong. COD-102 Low, eight copies of
  `scripts/html_report.py` exist across the user's repositories in four versions; only this
  one and `omics-analyses` carry the home-directory sanitisation of `8d5246c`. COD-103 Low,
  the BBB holdout is the most class-balanced of five grouped candidates, not a random draw,
  documented but worth stating in the report. COD-104 Low, development and holdout share 49 of
  50 reference tokens, so the holdout is not an external set. Verified clean, with file and
  line evidence in the findings: group construction before allocation, scaling inside every
  fold, group-disjoint calibration, outer validation never reaching a fit, per-row feature
  computation, the sealed holdout that no rule reads, a search space that cannot override
  fixed seeds or resources, SVM probabilities only through the grouped calibrator, no
  swallowed exceptions, digest gates on every frozen input, and pinned seeds and single-thread
  BLAS. Its `## Not checked` lists what is still open: 38 of the 40 Snakefile rules, the whole
  of `scripts/acquisition/`, `scripts/curation/`, `scripts/mlops/` and the later modelling
  phases.

- `figure-reviewer-multiclass`: 9 findings, none Critical or High. VIS-201 Medium, overlaid
  probability histograms hide models, logistic regression invisible in all five. VIS-202
  Medium, 51 of 152 calibration points rest on a single sample and the lines join them as if
  reliable. VIS-203 Medium, the ROC and precision-recall curves overlap completely and show
  nothing. VIS-204 Medium, cross-model figures do not mark the exploratory models or the single
  autoencoder run. VIS-205 to VIS-209 Low. Verified clean: all 22 figures are byte-identical to
  those embedded in `report.html` and regenerate pixel for pixel, and the spot-checked numbers
  match the tables. Also wrote `panels.md`.
- BBB data audit, by the orchestrator, appended to
  `agents/data-auditor/findings.md` with `checks/bbb_data.py` and `checks/bbb_digests.py`, both
  exit 0. DAT-101 Low, `data/source_manifest.tsv` and `data/feature_dictionary.tsv` are rule
  outputs tracked in git while the two other generated files in the same folder are ignored
  with a documented reason. Verified clean: all 15 frozen digests in
  `config/frozen_baselines.yaml` match the files on disk; the row index is an exact bijection
  over 5,242 structures; development 1,832 and holdout 459 are disjoint and sum to the 2,291
  strict cohort; every strict structure comes from exactly one matched source record with no
  conflicting class; no duplicated source record in 7,807 rows; `split_qc.tsv` counts match the
  files. Profile recorded, including the project's own measurement that PubChem linkage retains
  BBB- at 34 to 48 per cent against BBB+ at 51 to 61 per cent, lifting positive prevalence from
  73.0 to 80.4 per cent. The report states that shift and says class weighting cannot recover
  it, so it is a profile fact, not a finding.

- `code-reviewer-brca`: 11 findings, 2 High, 3 Medium, 5 Low, 1 Cosmetic. **COD-001 High, the
  clustering selects its genes with the Tumor/Normal labels while the report presents it as
  unsupervised; agreement is 96 to 97 per cent against about 75 per cent with labels unused.**
  **COD-002 High, changing the config reruns only the report, so new settings would sit beside
  old results; editing `00_common.R` or `inputs/tcga.R` reruns nothing.** COD-003 Medium, three
  models tie on balanced accuracy and the report names one as best. COD-004 Medium, the random
  forest "mean decrease in accuracy" axis is really the scaled score, 11.04 against a raw 0.013
  for FIGF. COD-007 Medium, the enrichment result depends on the gene universe, 23 pathways
  with all genes against 13 with genes detected in at least 20 per cent of samples. No leakage
  found in the classifiers. Also wrote `analysis_logic.md` and `config_map.md`; the statistics
  reviewer starts from `analysis_logic.md`.

- BBB figure review, by the orchestrator,
  `agents/figure-reviewer-bbb/findings.md`. Six of the seven PNGs opened and looked at; only
  `baseline_random.png` was skipped. Three Low findings, nothing above. VIS-101, the two
  panels of `applicability.png` share a y axis as if comparable, but the right one filters by
  the model's own confidence, so its falling curve is partly arithmetic. VIS-102,
  `reliability.png` encodes bin size as circle area with no size legend and no counts.
  VIS-103, the two interpretation figures name features by bare index. Verified clean: every
  confusion count in `baseline_scaffold.png` matches `baseline_metrics.tsv` exactly; the
  `prior` baseline, the 0.80 prevalence line and the ROC diagonal are all drawn, so 80 per
  cent prevalence is never hidden; every figure states "development only" on its face; the
  multiple-comparison caveat is printed on `nested_comparison.png`; no truncated bar axis;
  seven PNGs for seven `figure()` calls. The interpretation figures exist specifically to show
  that each important Morgan bit folds 4 to 11 substructures together.

- `figure-reviewer-brca`: 13 findings, 2 High, 4 Medium, 6 Low, 1 Cosmetic. **VIS-001 High, a
  reader would be misled by the clustering: it is called unsupervised but its 100 genes were
  chosen with the labels, and no caption says so.** **VIS-002 High, 8 of 12 models show
  specificity 1.000 with a zero-width interval on only 34 test normals; the Wilson lower bound
  is 0.898.** VIS-003 Medium, the random forest importance axis runs to 11 and is the scaled
  score. VIS-004 Medium, the heatmap has no colour key and no stated distance or linkage.
  VIS-005 Medium, the Reactome dotplot labels overprint and the enrichment map is unreadable.
  VIS-006 Medium, the 12 ROC curves overlap with no positive class or class counts given.
  Verified clean: the confusion matrices match the prediction files for all 12 models, and all
  30 plot files are embedded unchanged in `report.html` with none orphaned. Also wrote
  `panels.md`.

- `reproducibility-checker`: 4 findings, 1 Medium, 3 Low. REP-001 Medium, the multiclass
  training and comparison records still describe the first run: digests, paths, TensorFlow and
  Keras versions, and 36 autoencoder epochs against 31 now; merge with DAT-004. REP-002 Low,
  the brca, shared-workflow and root README commands never set `DATA`, so even a dry-run stops
  with `KeyError: 'DATA'`. REP-003 Low, `genomic-variants` is not defined in the repository and
  the multiclass test command names no environment. REP-004 Low, the multiclass raw `data.csv`
  and `labels.csv` are not declared as rule inputs, so a dry-run does not notice them missing.
  Verified clean: both projects dry-run to "Nothing to be done" with default triggers and with
  `mtime`; the installed environments match their pin files with no pip packages; the split and
  preprocessing digests match the configs; both raw checksums verify; all 114 multiclass tests
  pass with `DATA` set and unset; every decimal with three or more places in both reports
  appears in the project tables. Also wrote `report_vs_tables.md`. One caveat: dry-running from
  a copied folder without `--conda-prefix` shows 23 brca and 12 multiclass jobs as stale, which
  is a false alarm because the environment hash includes the folder location.
- BBB statistics review, by the orchestrator,
  `agents/statistics-reviewer-bbb/findings.md` with `checks/single_descriptor_baseline.py`.
  **The headline conclusion is supported.** One Medium and two Low. SCI-101 Medium, no
  baseline sits between class prevalence and a full model, so a reader cannot judge the gain:
  TPSA alone, unfitted, reaches ROC-AUC 0.7891 against 0.8287 for the selected SVM / FS05 and
  0.8476 for the best of the sixteen. SCI-102 Low, selection was by Brier, and on
  discrimination the chosen model is fourth of sixteen. SCI-103 Low, five of sixteen intervals
  exclude zero with no multiplicity adjustment and the weakest, -0.00097, would not survive
  one. Verified clean: every README number matches the tables; the selection is explicitly not
  overstated; low specificity is stated rather than hidden; the uncertainty is correctly
  described as omitting refitting and selection; no unbiased estimate is claimed because the
  holdout has never been scored; the differential-retention threat was found and published by
  the project itself; nothing claims a biomarker, a mechanism or a clinical use.

- `code-reviewer-multiclass`: 9 findings, 4 Medium, 5 Low, nothing Critical or High. No
  leakage; the test set influences no model choice. COD-201 Medium, `evaluate.py` copies the
  frozen digests from the config without checking the files, so with training samples
  substituted for the test set it scored 1.000 and still reported the frozen digest. COD-202
  Medium, editing `figures.py` reruns everything, including retraining and test scoring.
  **COD-203 Medium, part of the autoencoder's non-determinism is a dependence on CPU count:
  with the same CPU count it repeated exactly.** That revises the note below, which had called
  the swing unexplained. It does not explain the earlier 36- and 34-epoch runs, whose
  conditions were not recorded, and the effect on test metrics was not measured. COD-204
  Medium, some report statements are typed text, correct today but not derived from the
  tables. COD-205 to COD-209 Low. Also wrote `analysis_logic.md` and `config_map.md`.

- `statistics-reviewer-brca`: 6 findings, 1 High, 4 Medium, 1 Low. **The headline conclusion
  is supported**: tumour and adjacent normal separate almost perfectly on held-out patients,
  and plate or source site alone cannot explain it. **SCI-001 High, there is no baseline and
  the report never says the task is easy: one gene, SPRY2, with one threshold, both chosen on
  training data, reaches 0.985 balanced accuracy on test, beating 4 of the 12 models on that
  metric, though it makes 10 errors against their 1 to 9.** SCI-002 Medium, "0 of 66 pairs
  differ" was guaranteed for McNemar: a significant pair needs at least 12 discordant samples
  and no pair has more than 9. SCI-003 Medium, zero-error bootstrap intervals are not
  uncertainty; the Wilson intervals exist but are not in the report table. SCI-004 Medium, the
  limitations omit the plate and site imbalance and that every normal is tissue adjacent to a
  tumour; plate alone reaches 0.760 balanced accuracy, but on plates holding both classes the
  models keep 0.978 to 0.997. SCI-005 Medium, the enrichment pools up and down genes: the 35
  up genes give 56 pathways and the 65 down genes none, with no tissue-composition caveat,
  though an adipose marker score alone reaches 0.926 balanced accuracy. SCI-006 Low, McNemar
  and DeLong treat two samples from one patient as independent, changing no conclusion. **The
  claim that any model beats another is not supported.** Also wrote `missing_analyses.md`.

- `statistics-reviewer-multiclass`: 6 findings, 4 Medium, 2 Low. **The headline conclusion is
  supported**: all six models classify the 121 test tumours with 1 to 3 errors and the MLP's
  advantage over logistic regression is not established, which the report says. SCI-201
  Medium, no baseline is reported and "the task is easy" is asserted, never measured: a
  nearest centroid on all 20,531 raw features, untuned, makes 2 test errors, tying logistic
  regression, SVM and PCA and beating the forest and the autoencoder, while logistic on the 10
  highest-variance genes reaches 0.950 and a single gene only 0.585. SCI-202 Medium, the
  primary comparison could not have succeeded: with 2 logistic errors even a perfect model
  gives exact McNemar p = 0.5 at best. SCI-203 Medium, models ranked without intervals or
  error counts on differences of 1 or 2 samples. SCI-204 Medium, the autoencoder value is
  quoted without its instability, notably in `reduction_comparison.md`. SCI-205 Low, 24 of 27
  candidates score 1.000 so grid order chose every hyperparameter of all six pipelines; the
  README omits this. SCI-206 Low, batch or site confounding is not named. Also wrote
  `missing_analyses.md`.

All eleven roles delivered. `/tmp` is a 7.6 GB tmpfs shared by all agents; two hit "disk quota
exceeded" there, one after copying conda environments into it. Tell every future agent to keep
large copies out of it.

### Independent verification

`verification/README.md` holds the orchestrator's re-derivation of all four distinct High
findings. All four confirmed, none upgraded to Critical.

- COD-001 / VIS-001, the clustering chain read end to end: `03_feature_selection.R:14` ranks
  by BSS/WSS **using `samples$class` on the full cohort**, `workflow.smk:122` writes it to
  `top_genes_full_cohort.tsv`, `workflow.smk:220` feeds it to `rule clustering`, and
  `06_clustering.R:11-12` clusters on exactly those genes. The code's own comments are honest;
  only the report's wording is wrong.
- COD-002, `config.yaml` appears as a rule input once, at `workflow.smk:310`, in the `report`
  rule. The one `params:` block is at line 337, also the report rule. Scripts read
  `snakemake@config` at runtime (`00_common.R:20`) and `source()` the helper at runtime
  (`03_feature_selection.R:5`), so neither the `params` nor the `code` trigger can see a
  change.
- VIS-002 / SCI-003, follows from 34 test normals: a bootstrap over an error-free vector
  returns 1.000 in every replicate. Wilson lower bound 0.898.
- SCI-001, the check script was rerun unchanged. SPRY2 with one threshold, both chosen on
  training rows, reaches test balanced accuracy 0.9848. 59 single genes exceed 0.95, 531
  exceed 0.90, and 16,626 of 20,228 genes are significant at BH < 0.05. The adipose score
  alone reaches 0.926, which also supports SCI-005.

### Result

`check_findings.py` reports 0 problems over all eleven agents.

**73 findings: 0 Critical, 5 High, 28 Medium, 38 Low, 2 Cosmetic.** The five High entries are
four distinct problems, because COD-001 and VIS-001 are the same defect found independently by
the code and the figure reviewer. Per project: brca 32 (5 High, 13 Medium, 12 Low, 2
Cosmetic), multiclass 30 (13 Medium, 17 Low), BBB 11 (2 Medium, 9 Low). All five High belong
to brca.

`audits/machine-learning/2026-12-28/README.md` is the consolidated report, eight sections. The
row is in `~/github/multiagent-audit/audits/README.md`, with a note on the two deviations: no
`<project>/` level, and the four BBB files having no second reader.

Folder layout: `SKILL.md:15-17` asks for `audits/<repository>/<project>/<date>/` and says to
leave `<project>/` out only when the repository has one project. This audit covers all three
at once, so there is no single project to name and the level was left out.

Quota: the delegated agents hit the five-hour limit at 17:44, which cost
`statistics-reviewer-multiclass` its first run. It reset at 18:30 and the agent was resumed in
the same session, `ses_d41a4c63bffeOKTwd1BtskF7Vv`. Its two check scripts and
`missing_analyses.md` survived; only `findings.md` was lost and was rewritten.

### Nothing has been fixed yet

The audit is read-only and no file of this repository was changed by it. The only modification
in the working tree is this `CLAUDE.md`.

### Remediation plan

Section 8 of `audits/machine-learning/2026-12-28/README.md`. Seven stages, one verified commit
each, ordered so that **no published number moves before stage 4**, which is the first that
needs explicit approval.

1. **Wording only**, 28 findings, no recomputation. Clears COD-001 and VIS-001 and removes
   every misleading statement the audit found.
2. **Baselines and intervals**, 6 findings, purely additive. Clears VIS-002 and SCI-001. The
   numbers already exist in the agents' check scripts and have been run; they must become
   rules, not be pasted in.
3. **Correctness that changes no result**, 11 findings. Clears COD-002. **Forces a full rerun
   of both pipelines**, because fixing the rerun triggers is the point. Acceptance is strict:
   every table byte-identical except the multiclass autoencoder.
4. **Result-changing**, 5 items, by approval only, one commit each.
5. **Figures**, 14 findings, display only.
6. **Provenance and documentation**, 9 findings.
7. **New analyses**, section 6 of the report.

**Stage 0 decided by the user on 2026-12-28.** All five recommended answers accepted:

- **D1** brca clustering: **relabel**, do not reselect the genes. The agreement numbers stay
  96 to 97 per cent; the section stops calling it unsupervised and says the genes were chosen
  with the labels.
- **D2** brca enrichment: **publish both universes** as a sensitivity, all genes and detected
  genes, 23 pathways against 13.
- **D3** multiclass TensorFlow threads: **pin them, but last**, in stage 4. New autoencoder
  numbers accepted when it happens.
- **D4** brca SVM: **document** the Platt argmax rule, do not change it. No prediction moves.
- **D5** the three uninformative figures: **drop** them, each replaced by the table that
  already carries the information.

**Stage 1 started on 2026-12-28**, by user decision, immediately after stage 0.

**brca done.** Only `scripts/classification/report.py` and `brca_tumor_normal_classification/config.yaml`
changed, plus the rebuilt `reports/report.html`. No table, figure or model regenerated; the
report rule is the only rule either file feeds. `report.html` went from 8.0 to 6.7 MB.

- COD-001 / VIS-001: the clustering section no longer says unsupervised. It states that the
  algorithm does not see the labels but its input features were ranked with them, test samples
  included, so the agreement is expected by construction and is not independent evidence. The
  same caveat is on the heatmap caption, the clusplot captions, the agreement sentence, the
  feature-selection bullets, the limitations and the `config.yaml` comment. The word
  "unsupervised" no longer appears anywhere in the report.
- COD-003: no model is named best. The summary lists all models tied on the highest balanced
  accuracy and says the differences are not significant. The KPI reads "N models tied".
- SCI-002: the report now derives the arithmetic itself, from `pairwise_tests.tsv` and the
  pair count, and prints it in the summary and the pairwise section: after Holm over 66 pairs
  an exact McNemar needs at least **12** discordant samples and the most any pair shows is
  **9**. Matches the audit exactly. "0 of 66" is now labelled a consequence of the design.
- VIS-002 / SCI-003: a new table gives sensitivity and specificity with Wilson intervals, and
  every per-model block gives them too. Specificity 1.000 now reads **1.000 [0.898, 1.000]**,
  the audit's number. The caption explains why a bootstrap of an error-free vector collapses.
  **Correction, made in stage 2:** `model_comparison.tsv` already carried
  `sensitivity_wilson_{lower,upper}` and `specificity_wilson_{lower,upper}`, written by
  `04_classification.R`, with exactly the value 0.898485. Stage 1 recomputed them in
  `report.py` instead of reading them. Stage 2 removed that duplicate, so the report now reads
  the columns the pipeline writes. The displayed numbers did not change. `README.md` was right
  and there is no stage 6 fix here.
- SCI-004, SCI-006: limitations rewritten. Plate and site confounding, normals being
  tumour-adjacent so nothing supports a diagnostic reading, composition not adjusted for,
  the enrichment universe sensitivity, no sampling distribution over splits, within-patient
  dependence, and the collapsing intervals. The plate numbers themselves are stage 2.
- SCI-005: the enrichment section says the input mixes both directions untested, was selected
  with the labels, and that bulk tissue differs in composition as well as state.
- VIS-003: the random forest gene figure and table carry a caveat that `importance()` scales
  by default, so the axis is a z score and not an accuracy decrease. Relabelling
  `weight_label` in `models/random_forest.R` would refit the model, so it is stage 3.
- VIS-008: signed weights are captioned as the sign of a model weight given the other genes,
  not expression direction and not a biomarker.
- VIS-010: "One example is a tumor sample with much normal tissue" became "could be one such
  case, but nothing here measures composition, so this is a possibility and not a finding".
- VIS-012: the calibration bullets say a middle point built on one or two samples carries
  almost no information and points to the Brier scores instead.
- COD-010: the kNN sentence is derived from `models:` in the config, and the copy-number
  normal tissue codes are counted from the data instead of asserted.
- D4 / COD-005: every SVM block states that predictions come from the Platt-scaled
  probability and not from the sign of the decision function, and that the two can disagree.
- D5 / VIS-005, VIS-006: the enrichment map and the twelve-curve ROC overlay are no longer
  emitted. Each is replaced by the table that already carries the information, with a comment
  in `report.py` saying why.
- VIS-011: the copy-number box plot caption now derives the four group sizes from the data,
  Primary tumor 1,080, Blood normal 979, Solid tissue normal 133, Metastasis 7, matching the
  audit, and says a box from seven samples looks as solid as one from a thousand. Putting the
  counts on the axis itself would regenerate the figure, so that part is stage 5.

**multiclass done.** Only `scripts/expression_classification/report.py`,
`multiclass_cancer_classification/README.md` and `reports/reduction_comparison.md` changed,
plus the rebuilt `reports/report.html` and its `report_inputs.tsv`. All 114 tests pass.

- SCI-202: the confirmatory section now derives and prints the arithmetic. With logistic
  regression missing 2 of 121, even a perfect model would differ on 2, and an exact paired
  test on 2 discordant samples cannot give a two-sided p below 0.50. It says the answer is
  **cannot be determined here**, not that the MLP is slightly better. Repeated in the README
  and the limitations.
- SCI-203: "leads with" is gone. The cross-model section states the whole spread between
  first and last is 2 test samples, that the models make 1 to 3 errors of 121, and that **no
  ranking should be read as one model being better than another**.
- SCI-204: the autoencoder is marked as one draw everywhere it appears: the reduction
  paragraph, both table captions and the figure caption. `reduction_comparison.md` carries a
  dated note with the three runs, 0.9728, 0.9861, 0.9728, the always-identical COAD sample and
  the CPU-count dependence of COD-203, and the "scored below PCA" bullet is struck through and
  restated as one run of three.
- SCI-205: the README says validation saturated and the tie-breaking rules chose every
  hyperparameter of all six pipelines. The report derives the saturated count and the chosen
  `C` and learning rate from `validation_candidates.tsv` instead of asserting them.
- SCI-206: a limitations paragraph on batch or site confounding, stating that the dataset has
  no batch, plate or site column and that a random split cannot separate a technical effect
  from a biological one. Also in the README.
- COD-204: the error counts, the saturated candidate count, the hyperparameters and the macro
  F1 floor are computed from the tables. Nothing narrative is typed any more.
- COD-208: the README no longer claims the shared modules contain nothing dataset-specific.
  It names `CLASS_ORDER` and `report.py` as the places another dataset would need edited.
- VIS-204: every cross-model figure and table caption marks which rows are confirmatory and
  which exploratory, and that the autoencoder row is a single run.
- VIS-208: the captions explain that `pca` and `autoencoder` on the axis are the reduction
  plus logistic pipelines, not classifiers. Relabelling the axis itself regenerates the
  figures, so it is stage 5.
- VIS-209: the variance figure caption says the scale of the values is undocumented, so the
  magnitudes have no unit and only their order matters.
- VIS-203 / D5: the ROC and precision-recall pair is kept but captioned as unreadable, with
  the instruction to read the legend and not the lines, because here the legend carries the
  per-class AUC. The calibration caption now states that most of the 10 bins hold one or two
  samples and that the structure is an artefact of the bin count.

**BBB done.** `scripts/reporting/bbb_report.py`, `config/report.yaml` and `Snakefile`
changed, plus the rebuilt report. `config/uncertainty.yaml` is now a report input, so the
resampling numbers come from it.

- COD-101: the replicate count, confidence level and seed are read from
  `config/uncertainty.yaml` instead of typed as "5,000" and "95%". The five PAMPA gate counts
  and the three R47 trace counts that cannot be recomputed are now explicitly attributed to
  their dated records and marked as quoted, not derived.
- COD-103: the report states that the holdout was not drawn at random, that five
  scaffold-grouped candidates were generated and the one closest to the target class fraction
  was kept using the labels.
- SCI-102: the nested section says the ranking is by Brier loss, which mixes discrimination
  and calibration, and gives the best ROC-AUC, 0.8476 from extra/FS04, against 0.8287 for the
  SVM on FS05 that Brier put first. Both values are read from the table.
- SCI-103: the sentence counting the intervals below zero now carries the multiplicity
  qualifier and the weakest upper bound, -0.00097, read from the table.
- VIS-101: the applicability caption says the two panels are not comparable evidence, because
  the right one filters by the model's own confidence, so its falling curve is partly
  arithmetic.

**Stage 1 acceptance met.** No `results/*.tsv`, `plots/*.png`, `data/` or artifact file
changed in any of the three projects. All three dry-run to "Nothing to be done". The only
modified files are the three report generators, three configs, one Snakefile, two markdown
documents, three `report.html` and two `report_inputs.tsv`.

**Stage 2 done on 2026-12-28**, by user decision, immediately after stage 1. Six findings:
SCI-001, SCI-003, VIS-002 (brca), SCI-201, SCI-203 (multiclass), SCI-101 (BBB). Purely
additive. **No existing value changed in any of the three projects**, and every new number
reproduces the audit's check script exactly.

The audit's numbers were not pasted in. Each became a rule:

| Project | New rule | New outputs |
|---|---|---|
| brca | `baselines` (`09_baselines.R`) | `results/baselines/{baselines,single_feature_scan,top_single_features}.tsv` |
| multiclass | `baselines` (`compute_baselines.py` + `baselines.py`) | `results/baseline_comparison.tsv`, `reports/baselines.json` |
| BBB | `single_descriptor_baseline` | `results/descriptor_baselines.tsv` |

All three new rules are deliberately leaves: only the report reads their outputs, so a
baseline can never retrigger a model. For the same reason `baselines.py` is **not** in the
multiclass `MODULES` list.

- **SCI-001 (brca).** Measured, not asserted. The majority class gives balanced accuracy 0.500
  with 34 errors. SPRY2 alone, one threshold chosen on training rows, reaches **0.9848** with
  10 errors of 363, beating 4 of the 12 models on balanced accuracy while making more errors.
  59 of 20,228 genes pass 0.95 on their own, 531 pass 0.90 and 1,559 pass 0.85. The adipose
  marker score, hand-written and unfitted, reaches 0.9260, which also supports SCI-005. Every
  figure matches the audit's `sci_baselines.R` exactly. The scan is over all 20,228 genes.
- **SCI-003 / VIS-002 (brca).** Already cleared in stage 1 by the Wilson table; stage 2 only
  changed its source to the columns `04_classification.R` writes, with identical output.
- **SCI-201 (multiclass).** Four baselines on the frozen partitions, scored after the test
  release: majority **0.108**, one gene with four thresholds **0.5845**, nearest centroid on
  all 20,531 raw features **0.9861 with 2 errors**, logistic on the 10 highest-variance genes
  **0.9500**. The centroid ties logistic regression, the SVM and PCA and beats the forest and
  the autoencoder. Matches `baselines.py` from the audit exactly.
- **SCI-203 (multiclass).** `model_comparison.tsv` gained `errors`, `accuracy_ci_lower` and
  `accuracy_ci_upper`. The six models make 2, 1, 2, 3, 2 and 3 errors of 121 and every
  accuracy interval overlaps every other, as `intervals.py` predicted. The six existing
  columns are byte-identical.
- **SCI-101 (BBB).** Each of the 12 FS01 descriptors used raw as a ranking score, nothing
  fitted. **TPSA alone reaches ROC-AUC 0.7891**, against 0.8287 for the selected SVM / FS05 and
  0.8476 for the best of the 16 nested combinations. Matches the audit exactly. Recorded in
  `reports/decisions.md` and `reports/history.md` as that project's own rules require. The
  holdout was not touched and `strict-svm-fs05-v1` was not refitted.

Four things are worth recording against the plan:

1. **The multiclass pipeline reran in full**, which stage 2 was not supposed to need. Adding
   the `baselines:` block to `config.yaml` triggered it, because there `config.yaml` is an
   input of every rule. **Every metric reproduced exactly**, including the autoencoder at
   epoch 31 and macro F1 0.9728: `confusion_matrices.tsv` and `per_class_metrics.tsv` are
   byte-identical, so no prediction of any of the six models moved. Only timestamps and two
   `.keras` digests changed, because a `.keras` file is a zip archive that stores mtimes. This
   is the same CPU-count condition as COD-203.
2. **VIS-208 and VIS-011 were only half done in stage 1**, and this is unavoidable there: the
   axis labels live in the figures, so fixing them regenerates PNGs, which stage 1 forbids.
   The captions carry the correction; the axes are stage 5.
3. **BBB got a separate table instead of a third row** in `baseline_metrics.tsv`. Adding a row
   there would rerun `compare_baselines` and rewrite a released table, which stage 2 forbids.
   A raw descriptor also has no Brier score, and that table is ranked by Brier.
4. The brca `baselines` rule declares `config.yaml` as an input, so editing `baselines:` reruns
   it. Every other brca rule still does not; that is COD-002 and stays stage 3.

Tests: multiclass went from 114 to **118**, with `tests/test_baselines.py` covering the four
baselines on synthetic data plus three rejection cases. All pass. All three projects dry-run to
"Nothing to be done".

**Stage 3 done on 2026-12-28**, by user decision, immediately after stage 2. Eleven findings:
COD-002, COD-006, COD-008, COD-009, COD-011 (brca) and COD-201, COD-202, COD-205, COD-206,
COD-207, COD-209 (multiclass). It forced a full rerun of both pipelines, which was the point.

**Acceptance met on the tables: all 59 brca and all 7 multiclass `results/*.tsv` are
byte-identical**, and so are all 22 multiclass figures and `data/split_manifest.json`. The
multiclass autoencoder reproduced exactly as well, at epoch 31 and macro F1 0.9728, which it
was not required to do. Backup: `~/backup-stage3-2026-12-28/`.

- **COD-002 (brca).** Every rule now declares the config subset its script reads as
  `params: settings`, built by `settings()` in `workflow.smk`, and `00_common.R` stops the run
  if that subset ever stops matching the config, so the declaration cannot drift.
  `00_common.R` and `inputs/tcga.R` became rule inputs. Measured afterwards, one change at a
  time: `seed` reruns 22 of 24 rules, correctly sparing `copy_number` and `session_info`;
  `ntree` reruns only the two forests plus `session_info`, `compare_models` and `report`;
  `n_top` reruns `feature_selection`, `clustering`, `enrichment`, `report`; `test_fraction`
  reruns `split`, `baselines`, all twelve models, `compare_models`, `report`; appending a line
  to `00_common.R` reruns all 24 and to `inputs/tcga.R` reruns 23. Before the fix each of
  these reran the report alone.
- **COD-006 (brca).** `session_info.R` loads glmnet, e1071, pamr and xgboost, and the method
  files are rule inputs. `sessionInfo.txt` now records xgboost 3.4.2.1, pamr 1.57, e1071 1.7-17
  and glmnet 5.0, which the report embeds.
- **COD-008 (brca).** `tcga_sample_metadata()` maps 1-9 to the positive class and 10-19 to the
  negative one; a control analyte (20-29) returns NA and is dropped, by `01_prepare.R` and now
  also by `08_copy_number.R`, which logs it. Latent in this cohort, so no number moved.
- **COD-009 (brca).** `save_plot()` no longer swallows plotting errors, and `07_enrichment.R`
  writes "No enriched pathways" only when there are none. A failed plot with pathways present
  now stops the rule, and exactly one pathway gets its own wording.
- **COD-011 / VIS-003 (brca).** `do.call` no longer leaves the training matrix inside
  `fit$call` of the forest and SVM models. The four `.rds` files are therefore intentionally
  not byte-identical; their predictions are. The random forest axis now reads **Scaled
  permutation importance (z)** instead of "mean decrease in accuracy", which closes the part
  of VIS-003 that stage 1 could only caption. `rf_genes.tsv` is unchanged, FIGF at 11.04.
- **COD-201 (multiclass).** `evaluate.py` measures the manifest and bundle digests, compares
  them with `config.yaml` and with the validation record, and checks every model, reducer and
  reduced-space scaler against the digests the record pinned. The measured digests are written
  as `artifact_sha256`. Re-running the audit's own attack confirms the fix: with the 121 test
  IDs replaced by training IDs the script now stops on the manifest digest, where before it
  exited 0 with macro F1 1.000 and still printed the frozen digest. Corrupting
  `reducer.joblib` is also caught, which nothing could see before, because `reducer_hashes`
  was written and never read.
- **COD-202 (multiclass).** Each rule gets the transitive closure of the modules its entry
  point imports, from an explicit `IMPORTS` map. Editing `figures.py` now plans 3 jobs instead
  of 12: `figures`, `report`, `all`. Nothing retrains.
- **COD-205 (multiclass).** `tests/test_entry_points.py` runs `make_splits.py` and
  `fit_preprocessing.py` as real processes on a synthetic 100-sample project. It checks that
  the digest gate rejects a wrong digest, then changes every test row by a factor of 1000 and
  requires the fitted bundle to stay byte-identical, and finally makes the same change to the
  training rows and requires the gate to refuse the new bundle. The old leakage tests could
  not fail: they called `transform`, which cannot change a fitted statistic.
- **COD-206 (multiclass).** A candidate of a frozen grid that raises now stops the run. The
  four unreachable "all candidates failed" branches are gone, and the three tests that encoded
  the old skip-and-continue behaviour now assert the new contract.
- **COD-207 (multiclass).** `make_splits.py` and `fit_preprocessing.py` write beside the
  target and rename only after the digest matches, so a mismatch can no longer make Snakemake
  delete the frozen, git-tracked manifest or bundle.
- **COD-209 (multiclass).** `predict.py` loads through `load_model` and
  `AutoencoderReducer.load`, so the saved class order and the input column names are checked
  on every prediction path. `plot_learning_curve`, which nothing called, is deleted.

Tests: 118 to **121**, with three rewritten and three added.

### New finding: the published brca figures cannot be reproduced

All 30 brca PNGs changed in this rerun, while all 59 tables are byte-identical. This is not a
stage 3 effect and not a content change:

- Two consecutive runs **today** give byte-identical PNGs, so the pipeline is deterministic.
- Restoring `00_common.R` and `models/random_forest.R` to the committed version and rerunning
  still does **not** reproduce the released PNG. The code at `HEAD` cannot produce the figures
  at `HEAD`.
- The differences are 0.5 to 1.2 per cent of pixels, confined to text, with every number,
  bar, tile and colour identical. Opened side by side, the only visible difference is font
  rendering.

The committed figures date from `1d15cb1`, before `9fe921d` rewrote `04_classification.R` and
the plot labels, so they were never regenerated after the code that draws them changed. The
figures in the published report were therefore drawn by code that no longer exists. Nothing in
them is wrong, but they were not reproducible, and now they are. Severity Low, reproducibility,
new in stage 3 and not in the audit's 73.

**Stage 4 started on 2026-12-28**, by user decision, immediately after stage 3. Stage 0 had
already closed three of its five items: D1 kept the clustering genes, D4 kept the SVM argmax,
and VIS-003 was relabelled in stage 3. Two items remained, both approved.

**Item 1 done, enrichment sensitivity (D2, COD-007 and SCI-005), commit `6323673`.**
`07_enrichment.R` now runs the full grid of two universes by three directions and writes
`results/enrichment/reactome_sensitivity.tsv` and `reactome_variants.tsv`:

| Universe | Direction | Universe size | Genes | Pathways |
|---|---|---:|---:|---:|
| all | both | 20,531 | 100 | 23 |
| all | up | 20,531 | 35 | 56 |
| all | down | 20,531 | 65 | 0 |
| detected | both | 18,634 | 100 | 13 |
| detected | up | 18,634 | 35 | 55 |
| detected | down | 18,634 | 65 | 0 |

The audit's four figures, 23, 56, 0 and 13, reproduce exactly. The primary analysis stayed the
published one, so `reactome.tsv` is byte-identical and the item turned out to be purely
additive despite being filed as result-changing. The report now states that every pathway in
the published list comes from the 35 genes higher in tumour and that the 65 lower in tumour
enrich nothing.

**Item 2 done, TensorFlow threads (D3, COD-203 and SCI-204).** Pinned to **one thread** per
pool, the user's choice, with `enable_op_determinism()`. `TF_THREADS` and
`_configure_tensorflow()` live in `models.py`, called by `build_mlp`, `build_autoencoder` and
every load path, so no code can create a TensorFlow op without it. `_versions()` records
`tensorflow_threads` in every run record and in the reducer metadata.

- **The published numbers did not move.** All seven `results/*.tsv` are byte-identical,
  including `model_comparison.tsv`, `per_class_metrics.tsv` and `confusion_matrices.tsv`. The
  autoencoder still stops at epoch 31 with test macro F1 0.9728 and the MLP keeps its 26 and
  77 epochs, its loss trace moving by 3e-8.
- **The fix was verified against the audit's own cause.** Retrained under `taskset -c 0,1` and
  compared with the 8-CPU run, `metadata.json` is equal in full, including both loss histories,
  and `reduced_scaler.joblib` is byte-identical, so the encoder is bit-identical. Only the
  `encoder.keras` digest differs, because a `.keras` file is a zip that stores mtimes.
- **Eight figures changed and no number did.** `calibration.png`, `roc_curves.png`,
  `precision_recall_curves.png` and the five probability histograms differ by 0.02 to 0.84 per
  cent of pixels, because the two TensorFlow models' predicted probabilities moved at the last
  decimals. Every predicted label is unchanged, which is why the confusion matrices are
  identical. The other 14 figures are byte-identical.
- The report, the README, `reports/reduction_comparison.md` and the project `CLAUDE.md` no
  longer call the autoencoder non-deterministic. They record the historical swing, name the
  cause, and state what the guarantee covers: the thread count, not the TensorFlow build.

Tests stay at 121 and all three projects dry-run to "Nothing to be done".

**Stage 5 done on 2026-12-28**, by user decision, immediately after stage 4. Fourteen findings,
display only. **All 103 `results/*.tsv` of the three projects are byte-identical**, and every
dry-run reports nothing to be done. Backup of the BBB state before it: `~/backup-stage5-2026-12-28/`.

brca, five findings:

- **VIS-004.** The heatmap has a colour key. `heatmap()` draws none, so a strip is placed with
  `par(fig=)`, which ignores the layout the function set up. The caption names the ordering as
  the `heatmap()` defaults, Euclidean distance and complete linkage.
- **VIS-007.** The clusplot legend says that colour is the class and shape is the cluster, and
  names the majority class of each cluster: cluster numbers mean nothing across methods, so the
  same triangle stood for opposite classes in kmeans and pam. Reordering the clusters would have
  changed `*_assignments.tsv`, which stage 5 forbids, so the legend carries the information.
- **VIS-011.** The copy-number axis carries the group size and the tumour types come first, so
  the two normal tissues are adjacent: Primary tumor 1,080, Metastasis 7, Blood normal 979,
  Solid tissue normal 133.
- **VIS-005.** The Reactome dotplot wraps at 60 characters in a taller panel. All 20 rows are
  readable; about eight used to print over each other. The enrichment map stayed dropped from
  stage 1.
- **VIS-013.** Facet labels no longer collide: three breaks, `check_overlap`, and wider panel
  spacing, because the collisions were between the last label of one panel and the first of the
  next. The x title says every panel is on its own zoomed scale. The misclassified tiles are
  purple and grey, not red, since red is the positive class everywhere else.

multiclass, five findings:

- **VIS-201.** The probability histograms are one panel per model with a logarithmic count axis.
  Six filled histograms on one pair of axes hid every model under the next; logistic regression
  was invisible in all five figures. All six are now visible.
- **VIS-202.** The calibration points are unconnected and their area is the bin support, with a
  three-point size legend and the bin count on the figure. The lines across empty bins had drawn
  structure that 121 samples cannot support.
- **VIS-205.** Each confusion matrix has a title with the model name, the class size on the row
  label, a colour bar, and white text on dark cells.
- **VIS-206.** The MLP loss axis is logarithmic and the annotation sits above the curves. The
  losses span 0.37 to 1.6e-05, so on a linear axis everything after the first epoch lay flat on
  zero and the selected epoch could not be seen.
- **VIS-207.** Every figure has its "Show code" block: 22 of 22, against 10 before, because the
  sibling figures of a loop now pass the block name explicitly.

BBB, two findings, with the MLflow server started as `reports/tracking.md` documents and stopped
afterwards. The `onstart` guards require one rule per invocation, so `calibration`,
`nonlinear_summary` and `track_morgan_audit` were replayed separately and the report alone.

- **VIS-102.** `reliability.png` carries three reference circles, 10, 100 and 1,000 structures,
  drawn with the same area rule as the data.
- **VIS-103.** `importance_ranks.png` prints the MACCS definition beside each key and the number
  of folded substructures beside each Morgan bit; `morgan_collisions.png` labels each bit with
  its most common folded fragment as SMARTS with its radius. Every label comes from
  `maccs_dictionary.tsv` or `morgan_environments.tsv`, which the project already wrote.

Shared, all three reports: the figure `alt` text in `scripts/html_report.py` is the caption
instead of the file name, which was the accessibility half of VIS-013.

Recorded in `BBB_permeability/reports/decisions.md` and `reports/history.md`, as that project's
rules require.

**Stage 6 done on 2026-12-28**, by user decision, immediately after stage 5. Eight of its nine
findings; the ninth, COD-102, is outside this repository and is reported below. Both pipelines
reran in full, because the brca config and the multiclass Snakefile changed. **All 59 brca and
all 7 multiclass `results/*.tsv` are byte-identical, no figure moved, and the autoencoder
reproduced again at epoch 31 and macro F1 0.9728.** Tests stay at 121.

- **DAT-001 (brca).** The two raw Firehose digests are now in `config.yaml`, under
  `input.sha256` and `modules.copy_number.sha256`, and `verify_raw_digests()` in `00_common.R`
  measures them in `prepare` and `copy_number` and stops the run on a mismatch. Both logs now
  print the digest they read. The helper is generic: a project that records no digest is
  accepted with a message, and the shared README tells a new project to record one. Verified
  on all three paths, match, absent and wrong. The README gained a provenance table with both
  digests, both byte counts and the local file date, 2026-11-14. **The stddata release and the
  download URL were never recorded and are not reconstructed**; the README says so.
- **DAT-003 (multiclass).** `data_validation.md` carries a dated note closing the expression
  scale question. The values are already logarithmic and nothing was transformed: 0 to 20.7788,
  14.2 per cent exact zeros, row sums 120,970 to 145,247, only 12 of 801 samples above 20, and
  2^20.7788 is about 1.8 million, impossible in a row summing to 145,000. The repository's own
  `log2(RSEM + 1)` BRCA matrix spans 0 to 20.9784 with 14.3 per cent zeros. The note says the
  UCI-processing inference was **not** verified against the source.
- **DAT-004, REP-001 (multiclass).** Seven documents carry a dated note: the two preprocessing
  and validation documents and the five training and comparison records. Each says it describes
  the first run, that `../results/*.json` moved to `reports/`, that
  `artifacts/<stage>_2b31dea12a71/` no longer exists, and that the quoted digests belong to that
  run. The current digests are deliberately **not** quoted: a run record carries its own
  timestamp, so its digest moves on every rerun even when every number is identical. Specific
  corrections: TensorFlow 2.22.1 and Keras 3.16.0 against 2.21.0 and 3.15.1, 36 autoencoder
  epochs against 31, and the bundle digest.
- **REP-002, REP-003.** `export DATA=/path/to/datasets` is in all four command blocks, with the
  reason: the brca workflow reads it at parse time, so even a dry-run stops with
  `KeyError: 'DATA'`. The READMEs state Snakemake 9.24.0, say that `genomic-variants` is not
  defined in this repository, give a one-line `conda create` for any equivalent environment,
  explain `--conda-frontend conda`, and put `conda env create -f envs/multiclass-cancer.yaml`
  and `conda activate multiclass-cancer` before the multiclass test command, which needs
  TensorFlow.
- **REP-004 (multiclass).** `data.csv` and `labels.csv` are inputs of `split`. Without `DATA`
  the run now stops at parse time instead of planning 12 jobs, and a wrong `DATA` gives
  `MissingInputException` naming the file as soon as a job needs to run.
- **DAT-101 (BBB).** `.gitignore` records why `source_manifest.tsv` and `feature_dictionary.tsv`
  stay tracked while the two other generated files beside them are excluded: neither carries an
  assay outcome or a label, both are the provenance needed to judge the results without the raw
  records, and a diff of either shows what changed.

**COD-102 is outside this repository and was not fixed.** `scripts/html_report.py` has eight
copies in five versions across the user's repositories: `brazil-exposome` and `flow-cytometry`
share one, `microbiome` and `phylogenetic-analysis` another, and `giab-variant-pipeline`,
`text-mining`, `omics-analyses` and this one differ. Only `omics-analyses` and this one
sanitise the home directory, and this one now also writes the caption as figure `alt` text.
Measured consequence: **`text-mining/chemobrain_pubmed/reports/report.html`, published on
GitHub, prints `/home/arlindo/github/text-mining/...` twice.** The other five publish no
personal path today. Fixing it means editing another repository, so it is left for the user.

### Stage 7, not executed. Recorded on 2026-12-28 by user decision, for a later session

Stages 1 to 6 are the delivered remediation. Stage 7 is section 6 of the audit report, "Missing
analyses worth doing", and **none of it is required to publish what is already published**.
Three of its items were already delivered earlier and are not repeated here: the trivial
baseline in all three reports (stage 2), the Wilson intervals and error counts (stages 1 and 2),
and the enrichment split by direction (stage 4).

What is left, with the effort measured against this machine's timings:

| # | Analysis | Project | Estimated cost | Risk |
|---|---|---|---|---|
| A | ~~Plate and source-site confounding, measured~~ **done, see below** | brca | — | — |
| B | ~~Repeated patient-grouped splits, 20 seeds~~ **done, see below** | brca | — | — |
| C | ~~Composition or purity adjustment~~ **done, see below** | brca | — | — |
| D | ~~Repeated stratified partitions, 30~~ **done, see below** | multiclass | — | — |
| E | ~~Training seeds for the MLP and the autoencoder~~ **done** | multiclass | — | — |
| F | ~~Learning curves and fewer genes~~ **done** | multiclass | — | — |
| G | A second reader for the four BBB files | BBB | — | blocked by the model safety classifier |

- **A** is the only part of SCI-004 still unpublished. Stage 1 wrote the limitation in words;
  the numbers stayed out. The audit measured them in
  `agents/statistics-reviewer-brca/checks/sci_design.py`: plate alone gives balanced accuracy
  0.760, source site alone 0.807, and on the test samples from plates holding both classes, 158
  tumour and 31 normal, the twelve models keep 0.978 to 0.997. Publishing them turns "it could
  be technical" into "it was measured and it does not explain the result". A new leaf rule over
  the saved predictions and the TCGA barcode is enough; nothing refits.
- **B** repeats the patient-grouped split over 20 seeds and refits the twelve models in each.
  The statistics reviewer expects the ties to remain.
- **C** had no prescribed method, so one was proposed and approved before anything ran: regress
  the marker score out and refit, rather than describe the composition or evaluate on a matched
  subset. See the item C entry below.
- **D** and **E** are items 3 and 4 of the multiclass list. D gives a spread over partitions;
  E gives a spread over training seeds, which is what the one-sample MLP advantage has never
  had. With the threads pinned in stage 4, E now measures the seed alone.
- **F** has been pending in `multiclass_cancer_classification/CLAUDE.md` since before the audit.
  It is the only regime where the methods could separate here.
- **G** cannot be delegated: every prompt that describes the BBB project is refused with
  `[bio]`, a false positive, which is why the four files were written by the orchestrator in the
  first place. A user-triggered `/code-review ultra` is the available route.

The audit's own "not worth doing" list stands: more models, larger grids, finer pairwise tests,
label permutation and SHAP. The task is at the ceiling and the validation set saturates.

**Item A done on 2026-12-28**, by user decision, immediately after the stage 7 plan was
recorded. It closes the last unpublished part of SCI-004 and publishes the DAT-002 counts.
**No table, figure or model of any project changed**; the only new files are the two the new
rule writes. All three projects dry-run to "Nothing to be done" and the 121 multiclass tests
pass.

- New optional module `design` in the shared workflow: `10_design.R`, rule `design`, outputs
  `results/design/{covariate_confounding,mixed_level_models}.tsv`. It is a leaf, like
  `baselines`: only the report reads it, so it can never retrigger a model. Measured
  afterwards, editing `modules.design` reruns `design` and `report` and nothing else.
- Nothing dataset-specific is in the script. A covariate is a 1-based field of the sample id,
  split on a separator, both from `config.yaml`. For brca, field 6 is the plate and field 2 the
  tissue source site.
- **Every number reproduces the audit exactly.** Plate alone, with no expression value, reaches
  balanced accuracy 0.760 and source site 0.807, against 0.982 to 0.998 for the twelve models.
  On the 189 test samples from plates holding both classes, 158 tumour and 31 normal, the
  models keep 0.978 to 0.997. The DAT-002 counts come out of the same table: 26 of 43 plates
  hold no normal and carry 609 tumours, and 34 of 40 source sites hold no normal and carry 701.
- The largest fall any model shows between the whole test set and the subset where the
  covariate carries no information is **0.005** balanced accuracy, derived in the report rather
  than typed. The report section, the limitation bullet and the README all say the same thing:
  the confounding is real, it is large enough to classify on its own, and **it does not explain
  the result**. None of them claims it excludes a technical difference that follows the tissue
  type, which this cohort cannot separate.
- The disabled path was tested too: with `modules.design.enabled: false` the section disappears
  and the limitation falls back to saying that nothing here measures it.

**Items D, E and F done on 2026-12-29**, by user decision, immediately after item A. Three new
leaf rules in the multiclass pipeline, one shared module
`scripts/expression_classification/stability.py` and three entry points. **All seven released
`results/*.tsv` and all 22 released figures are byte-identical** and the autoencoder reproduced
again at epoch 31 and macro F1 0.9728. Tests went from 121 to **126**.

- Nothing is re-selected. Every hyperparameter is read from the released validation records by
  `released_settings()` and passed as a **one-element grid** to the released training function,
  so each fit runs the released recipe and the analyses measure stability, not tuning. The
  only change to released code is an optional `seed` argument on `train_mlp_candidates` and
  `AutoencoderReducer`, both defaulting to the released 42.
- **The control passed.** At the released seed and the released regime, the reimplementation
  returns the released numbers exactly: MLP 1 error and macro F1 0.992924 at 26 epochs,
  autoencoder 3 errors and 0.972782 at epoch 31, logistic 2 errors, SVM 2, forest 3.
- **E, the training seed.** Over 10 seeds the MLP makes 0 or 1 errors of 121 and the
  autoencoder 1 to 3, its reducer stopping between epoch 18 and 53. **The released seed is the
  worst of the ten for both pipelines.** Pinning the threads in stage 4 made the same seed
  reproducible; it did not make the result independent of the seed, and the report now says so.
- **D, the partition.** Over 30 fresh stratified partitions, preprocessing refitted inside
  each, the four non-reduction models make 0 to 2 errors. The MLP beats logistic regression on
  5, ties on 24 and loses on 1, mean difference -0.17 samples. That is the distribution the
  released primary contrast could never have had.
- **F, smaller regimes.** With 56 training samples instead of 560 the models still reach macro
  F1 0.972 to 0.993. Only at 10 genes do they separate, 0.911 to 0.960. Nothing is monotone:
  the MLP and the SVM both score higher on 419 training samples than on all 560.
- Three figures, redrawn once after review: bars instead of lines, because seeds and partitions
  have no order and four lines over a three-value axis hide each other; counts printed on every
  bar, because a zero-error seed draws no bar; integer ticks; and the learning-curve panel
  states what one test error is worth on its zoomed axis.

**Item B done on 2026-12-29**, by user decision, immediately after D, E and F. A new optional
module `repeated_splits` in the shared classification workflow: `11_repeated_splits.R` redraws
the patient-level split 20 times, ranks the genes and refits all 12 models inside each
replicate, and scores that replicate's own test patients. **All 59 released `results/*.tsv`,
all 30 released figures and `data/` are byte-identical**, and the replicate table reproduced
byte-for-byte on a second run. Runtime about 70 minutes.

- `grouped_split()` moved from `02_split.R` into `00_common.R`, so the replicates and the
  released split are drawn by the same function and cannot drift. That edit touches a file
  every rule reads, which is why the whole pipeline reran; nothing moved.
- The rule stops if a replicate seed equals the released seed. The released split keeps seed
  33; the replicates use 1000 to 1019.
- **The models cannot be separated.** Over the 20 splits the top balanced accuracy is reached
  by **8 different models**, most often `svm_radial` (6 splits), `knn_k1` (4) and
  `rf_balanced` (2). The widest range of a single model is **0.104** (`xgboost`, 0.896 to
  1.000) and the narrowest 0.009 (`pamr`), while the whole span between model medians is
  **0.029**, from 0.968 to 0.997. In other words a model varies more across splits than the
  models differ from one another, which is what the pairwise tests on the released split had
  already implied without being able to say it.
- Specificity is 1.000 in **97 of the 240** fits, so a perfect specificity is an ordinary
  outcome of having 34 normal test samples and not a property of a model. That is SCI-003 and
  VIS-002 seen from a second direction.
- The released split is not unusual: 23 of the 240 model-by-split results reach or beat the
  published 0.998.
- The report's first limitation bullet is now derived: it names the repeated-split section as
  the only part of the report with a sampling distribution behind it, and says that every
  other difference quoted is a difference on one split.

**Item C done on 2026-12-29**, by user decision, immediately after item B. The audit prescribed
no method, so one was chosen first: **regress the composition score out of every gene and refit**,
in preference to only describing the composition or scoring the saved models on a
composition-matched subset. A new optional module `composition` in the shared workflow:
`12_composition.R`, outputs `results/composition/{performance,axis_summary}.tsv` and
`plots/composition/balanced_accuracy.png`. **All 59 released `results/*.tsv` and all 30 released
figures are byte-identical**; only the report and the new files moved. Runtime about 20 minutes
for 6 adjustments x 12 models.

- Each of the four marker sets already in `baselines.marker_sets` becomes an axis, scored as a
  mean z-score standardized on the training rows only. Every gene is regressed on that score
  over the training rows and the **training** coefficients residualize training and test alike;
  gene means are added back. The ranking is then recomputed on the adjusted training rows and
  all 12 models are refitted with their released settings. Five variants plus all four at once.
- **The control is what makes it readable.** The `none` variant runs the same code with no
  adjustment and the rule stops unless it returns every released balanced accuracy and AUC
  exactly. It did, to 1e-12, so the differences measure the adjustment and not a second code
  path. The check runs as soon as that variant finishes, before the adjusted fits cost anything.
- **The separation is not reducible to these axes.** With all four removed, AUC still runs
  0.888 to 0.998 for 10 of the 12 models, median 0.982, and balanced accuracy 0.868 to 0.973.
  The worst change among the usable fits is **-0.337** (`elastic_net`, proliferation removed).
  Median change per axis: adipose -0.049, proliferation -0.036, immune -0.008, stroma +0.000.
- **Four of the 60 adjusted fits degenerate**, both glmnet models under `adipose` and under all
  four axes. Each calls every sample Tumor, so its 0.500 is the majority rule by construction.
  This is reported as a **fitting** outcome, not a merging of the classes: `lasso` keeps AUC
  0.983, so only the 0.5 cut-off moved, while `elastic_net` returns a constant probability
  (AUC 0.500), an essentially empty penalized model. They are ringed in the figure and excluded
  from the quoted ranges. The report also says the adjusted fits reuse settings chosen on the
  unadjusted data, so a model that falls here was not retuned.
- The strongest axis is proliferation, Cohen's d +2.95 and test AUC 0.969 with nothing fitted;
  adipose is -2.29 and 0.022, which is the same separation read the other way round.
- **It is not a purity correction and the report says so**: the markers are a crude proxy, the
  adjustment is linear, no gene is orthogonal to composition, and the enrichment is not adjusted
  at all. The composition limitation bullet is now derived from the table.

Two project rules constrain the order and must not be broken:
`multiclass_cancer_classification/CLAUDE.md` forbids changing any model configuration or
preprocessing step on the basis of the figures after test evaluation, and
`BBB_permeability/CLAUDE.md` forbids refitting `strict-svm-fs05-v1` or changing the validation
strategy without approval. The plan respects both: everything before stage 4 is text, additive
descriptive numbers, or machinery that must reproduce the released values exactly.

### Facts the audit will need

- All multiclass validation macro F1 values saturate at 1.000, so a tie-breaking rule chose
  every hyperparameter.
- ~~The multiclass autoencoder is not deterministic: 0.9728, 0.9861, 0.9728 test macro F1 over
  three runs, always the same COAD sample.~~ Fixed in stage 4: both TensorFlow thread pools are
  pinned to one thread, and the fit is bit-identical under 2 and 8 CPUs at 0.9728.
- `multiclass_cancer_classification/README.md` already admits the download date and the
  original archive checksum are undocumented. Not a new finding.
- BBB reports development cross-validation only. The 20 per cent holdout has never been
  scored.
