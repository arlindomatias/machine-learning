# Project history

Working memory of `BBB_permeability` up to 2026-12-22, moved unedited from `CLAUDE.md`.
It holds the handoff notes, the original plan and the full session log.
Current state and active rules are in `CLAUDE.md`. Scientific decisions are in `decisions.md`.
Instructions below are historical. Append new log rows at the end of the table.

---

## BBB permeability — project plan and session memory

Read this file before working on `BBB_permeability/`. Update it at each handoff.
This is local working memory (`CLAUDE*` is Git-ignored). Keep approved scientific
protocols and reproducibility records in versioned project files as they are produced.
Use English in files and Brazilian Portuguese when communicating with the user.

### Current handoff

- **Quota stop rule (user, updated 2026-12-20):** Check the remaining OpenAI five-hour
  quota before delegating, at handoffs and during long work. If it falls below
  10%, stop project work and active agents as soon as safely possible, update
  this local memory with progress, limitations and restart instructions, commit
  and push only appropriate project changes, then pause until the user resumes.
  Keep `CLAUDE.md` local, never stage raw downloads, secrets or unrelated edits.
  Record any failed checks or push failures explicitly.
- **Last updated:** 2026-12-21.
- **Current effort override:** User requested medium effort on 2026-12-21.
  Apply medium effort to future specialist and reviewer delegations.
  This overrides the historical effort values below.
  Verify catalog support before dispatch; ask before substituting effort.
- **Completed:** phases 0–5 accepted. Latest phase 6 checkpoint `b16076b` published to `origin/main`.
- **Primary binary model:** user selected RBF SVM / FS05 (2026-12-20).
- **Next action:** resumed on 2026-12-21; identity-only overlap gate assigned to
  Cheminformatics `openai/gpt-6.2-sol#medium`, session
  `ses_d685ca102ffewQ4oZUWwOOjMqW`. Quota 95%, Git clean at `b16076b`,
  all three snapshot hashes verified. MLflow restarted; health returned OK.
  Preliminary identity diagnosis reported 15 holdout-connected SIDs, including
  three exact matches; incomplete tautomer enumeration prevents clearance.
  User approved independent CID confirmation, bounded symmetric tautomer
  processing and blocking unresolved/holdout-connected components on 2026-12-21.
  Gate integrated and executed: 438 confirmed SIDs, 15 holdout-connected,
  6 assay/9 development/4 holdout incomplete tautomer enumerations, zero candidates.
  Offline acquisition replay and both no-op dry runs passed. Independent reviewer
  `openai/gpt-6.2-sol#high`, session `ses_d6847865afferAYllYWt6Rmh2H`,
  verified code and artifacts, flagged DAG isolation. Added standalone-plan
  guard; 86 mixed-plan rejection checks and three allowed-plan checks passed.
  Reviewer confirmed correction with 129 mixed-plan checks and accepted the
  identity-only gate; orchestrator accepted on 2026-12-21. Zero candidates and
  outcome_access=false remain in force. Last quota 48%. Changes uncommitted.
  User approved deferring the expanded PAMPA outcome audit on 2026-12-21 and
  retaining the accepted 28-match audit. No active agents. Next: select the
  next phase 6 work unit with the user; phase 7 evaluation is not authorized.
  No new MLflow run.
  Resumption check: historical PAMPA snapshot 3/3 hashes verified, MLflow health
  HTTP 200, prior uncommitted changes preserved, OpenAI five-hour quota 30%.
  User approved bounded ABCB1/Metrabase source and assay-metadata review.
  Data Scientist `opencode/deepseek-v4.1-flash-free#high`, session
  `ses_d68397269ffeM16UW2O3RFchbk`, is reviewing access, rights, provenance
  and assay types only. Notes: `cache/abcb1-source-review/notes.md`.
  Notes delivered. Writer `opencode/deepseek-v4.1-flash-free#high`, session
  `ses_d68367bfdffeuTre95knvI32AU`, is creating `reports/abcb1_feasibility.md`.
  Independent reviewer `openai/gpt-6.2-sol#high`, session
  `ses_d68365e57ffeQkR25uc48yQPOg`, is checking source claims read-only.
  Independent source review completed: published counts, retirement and licensing
  caveats confirmed; reviewer relied on transcribed headers without rereading CSVs.
  Writer delivered corrections; final orchestrator acceptance remains pending.
  On resumption check remaining wording: opening still claims ABCB1 calls occur
  in CSVs without record verification; paragraph on BBB fields should explicitly
  limit absence to CSV schema rather than the full relational database.
  Quota reached 4%; paused under the user stop rule. No active agents.
  Save checkpoint includes approved PAMPA gate and pending ABCB1 documentation.
  Resumed with 94% OpenAI five-hour quota on 2026-12-21.
  Git remains at `b16076b`; nine prior staged files remain preserved.
  The previous save checkpoint was staged, not committed or pushed.
  Corrected both outstanding statements in `reports/abcb1_feasibility.md`.
  Accepted the documentary review and recorded acceptance in decisions.
  MLflow initially refused connections; restarted successfully, health returned OK.
  Historical PAMPA snapshot hashes verified: 3/3 passed.
  Staged and unstaged whitespace checks passed. Handoff quota: 89%.
  No agents launched. No new scientific runs or commits.
  User authorized bounded provenance search on 2026-12-21.
  Scope recorded in `reports/decisions.md`: documentary discovery only.
  Limit: ten sources and two archive services.
  No compound records, outcomes, downloads of database dumps or contacts.
  Data Scientist fallback: `openai/gpt-6.2-sol#medium`.
  DeepSeek offers low/high/max, so requested medium is unavailable.
  Quota before delegation: 85%. Independent review follows delivery.
  Data Scientist delivered `reports/abcb1_provenance_search.md`.
  Session `ses_d6565b58fffeVpQ9hQc0fkugmm` is idle.
  Archived listings identify v1.0 and advertise v1.1.
  Manual indexed; body, edition and dump remain unverified.
  Ten documentary sources and two archive services reported.
  Independent review completed: `ses_d655fccafffeZN2agP4m4t88lG`.
  Reviewer: `openai/gpt-6.2-sol#medium`; pre-dispatch quota 75%.
  Review limited to existing documentary sources and metadata.
  Principal claims independently confirmed; species semantics qualified.
  Clarified documentary-unit counting and unreproduced Arquivo.pt checks.
  Reviewer reported incidental HTML results/examples, excluded from conclusions.
  No compound dataset acquired or analyzed; no project holdout opened.
  Orchestrator accepted corrected report and recorded acceptance in decisions.
  Feasibility review now links the later v1.1 archival discovery.
  Whitespace check passed. Handoff quota: 67%. No active agents.
  User approved the manual and two-paper methods pass.
  Scope recorded in `reports/decisions.md` on 2026-12-21.
  Data Scientist resumes with `openai/gpt-6.2-sol#medium`.
  Data Scientist delivered `reports/abcb1_manual_methods.md`.
  Session `ses_d6565b58fffeVpQ9hQc0fkugmm` is idle.
  Manual v2015.02 documents the Metrabase 1.0 schema.
  Both primary methods remain inaccessible through tested routes.
  Source crosswalk unverified; researcher deleted temporary response files.
  Independent reviewer accepted: `ses_d655fccafffeZN2agP4m4t88lG`.
  Reviewer used `openai/gpt-6.2-sol#medium`.
  Manual hashes, edition, schema, definitions and rights reproduced.
  Added missing `published_label` limitation for externally linked records.
  Historical error-response hashes were not independently reproduced.
  Orchestrator accepted and closed the three-work documentary pass.
  Updated `reports/abcb1_manual_methods.md` and `reports/decisions.md`.
  Whitespace check passed. Handoff quota: 46%. No active agents.
  User approved deferring ABCB1 modelling on 2026-12-21.
  Decision recorded in decisions, README and manual review.
  Next: select the next phase 6 scope with the user.
  Phase 6 closure and phase 7 evaluation remain unauthorized.
  No primary-method verification or import crosswalk established.
  User requested the project report using the supplied HTML builder.
  Report author: `openai/gpt-6.2-sol#medium`.
  Active session: `ses_d65500abbffei09gqhm1cLUvR5`.
  Author owns `scripts/reporting/bbb_report.py` and `config/report.yaml`.
  Shared helper now matches the supplied omics-analyses file exactly.
  Created `bbb-report` and verified its exact Linux package lock.
  Added a report-only execution guard to the workflow.
  Current PATH resolves Snakemake 7.32.4, unlike historical 9.24.0.
  Initial dry run failed because default mamba was unavailable.
  With `--conda-frontend conda`, dry run parsed successfully.
  It proposed 86 jobs from historical provenance differences.
  None executed. Use the restricted report-only target for rendering.
  Next: integrate the author's input manifest and report rule.
  Render existing artifacts, validate HTML, obtain independent review.
  No holdout evaluation, fits or phase 8 completion authorized.
  Pre-dispatch quota: 63%. Independent review follows delivery.
  No record acquisition or scientific runs authorized.
  Important correction to the initial pilot suggestion: action_type counts are
  outcome access, not identity-only work. No such inspection is approved.
  Compound-level acquisition and outcomes require a separate scope decision.
  Independent review is required before expanded outcome access. On resumption check
  quota, Git, MLflow and the `phase6-pampa-v1` snapshot. The user approved
  a separate descriptive AID 1845228 audit of 438 SIDs / 437 CIDs.
  Check overlap and protect the binary holdout before reading more outcomes.
  Preserve the accepted 28-match audit. No fits authorized. LogBB deferred.
  Never refit `strict-svm-fs05-v1`. No test evaluation or promotion. In phase 7
  apply `predict_proba` for class 1 and explicit `p >= 0.5`, not `.predict()`.
- **Open decisions:** additional source eligibility, further endpoint definitions,
  mechanism taxonomy, evidence thresholds and final evaluation protocol.
  Proposed methods below are not approved decisions.
- **Evidence:** `mlops-tracking-smoke` run `d11bc72af3f84a258144221aaf28b2a6`
  at `http://127.0.0.1:5000`, recovery commands in `reports/tracking.md`.
  Audit v2 `8ed7a28ea80a47f7b731461074023daa` supersedes v1
  `4a4411081a304fda8c1fb100046a82c3` in `bbb-permeability-source-audit`.
  Initial dataset run `49b2f8f368884f66b18996cc42568501`; offline replay
  `47b3f62abb7f4f62919e97831ae3158b`, 14 inputs. No models yet.

### Objectives

Learn MLflow incrementally by building a reproducible small-molecule prediction
pipeline from PubChem-validated structures. Start with the probability of BBB+
versus BBB− using B3DB labels. The second target is a vector of separately
estimated probabilities for supported transport mechanisms, never generated text.
Mechanisms can coexist. Consider complementary logBB regression only if justified.
Distinguish BBB permeability, brain distribution, and passive permeability in
artificial membranes. Efflux may limit brain exposure; it is not proof of entry.

### Team and delegation

The current assistant is the orchestrator. Use the hybrid routing approved
on 2026-12-20. Main effort is a UI preference, not enforced by this file.
Keep handoffs short. The Data Scientist also owns data engineering.

| Role | Primary model | Alternative model | Reasoning effort | Exclusive responsibility |
|---|---|---|---|---|
| Orchestrator | GPT-6.3 Astra | GPT-6.2 Astra | Medium requested | Coordinate, integrate, verify acceptance evidence, request decisions, maintain this file |
| Data Scientist | DeepSeek V4.1 Flash Free | GPT-6.2 Sol | High | Audit sources, propose endpoints, acquire and integrate data, curate evidence and assess coverage |
| Cheminformatics Scientist | GPT-6.2 Sol | GPT-6.1 Sol | Medium | Chemical identity rules, structure standardization, descriptors, fingerprints and structural grouping |
| ML Scientist | GPT-6.2 Sol | GPT-6.2 Astra | Medium | Validation design, fitting, calibration, evaluation, interpretation and applicability |
| MLOps Engineer | DeepSeek V4.1 Flash Free | MiMo-V2.6-Flash Free | High | Environments, tracking infrastructure, packaging, registry and workflow automation |
| Bibliographic Researcher | Muse Ember 1.1 Free | Ask user | High | Resolve citations and document primary reference trails |
| Independent Reviewer | GPT-6.2 Sol | Muse Ember 1.1 Free | High | Independently check evidence, leakage, reproducibility and adherence to approved protocols |

Resolve actual model IDs and effort variants from the available catalog before
dispatch. Prefer the primary, then the listed alternative. Record actual model,
effort and fallback reason. If neither is available, ask the user before substituting.
Use a separate reviewer session; reviewers do not author or repair reviewed work.

#### Coordination and gates

1. On resumption, check this handoff, Git status, approved decisions and referenced
   outputs. Reconcile discrepancies before continuing.
2. Delegate bounded tasks with inputs, allowed files, output schemas, dependencies,
   validation checks and stop conditions. Specialists may implement approved work
   within their scope only. The orchestrator checks handoffs without repeating work.
3. Parallelize independent tasks within an open phase, e.g. source audits by dataset
   as separate work units or independent model runs on the same frozen split.
   Avoid concurrent edits to shared files. Exchange versioned contracts, manifests,
   output paths, commit IDs and MLflow run IDs rather than chat-only conclusions.
4. Require human approval **before adopting or changing** endpoints, inclusion or
   exclusion criteria, labeling rules, mechanism classes, validation strategy,
   final model selection criteria or project scope. Record the exact decision,
   date, rationale and affected outputs. Additional sources require scientific
   justification and orchestrator approval, plus human approval where applicable.
5. For conflicts, record competing claims and evidence, pause affected work,
   request independent review and escalate unresolved or scientific decisions to
   the user. Never assume missing evidence or approval.
6. Each phase requires documented outputs, passing checks, independent review,
   resolution of blockers and orchestrator sign-off before dependent work starts.
   Record justified no-go decisions for optional targets as valid outcomes.

### Planned layout and tooling

Create additional paths as needed.

| Path | Purpose |
|---|---|
| `BBB_permeability/data/` | Small inputs, metadata, intermediate objects and split manifests |
| `BBB_permeability/results/` | Final CSV/TSV tables only, including QC |
| `BBB_permeability/plots/` | PNG, PDF and SVG figures |
| `BBB_permeability/envs/` | Named, pinned Conda YAML files and matching `.linux-64.pin.txt` locks |
| `BBB_permeability/reports/` | Self-contained `report.html`, software/session information, protocols, decisions, data contracts and review records |
| `BBB_permeability/cache/`, `logs/` | Download caches and per-rule logs |
| `BBB_permeability/config.yaml`, `Snakefile` | Dataset-specific settings and one project workflow |
| `scripts/<role>/` | Repository-level, dataset-agnostic scripts called via `../scripts/<role>/` |
| `$DATA/BBB_permeability/` | Heavy downloads, large matrices, local tracking database and artifacts outside Git |

Use Ubuntu, Git, Conda and Python first; R only for a documented methodological
benefit. Read `DATA` from the environment. Keep secrets and heavy files out of Git.
Add Snakemake rules as reproducible processing steps emerge; keep MLflow server
management separate. Use `log:` for every rule and run `snakemake -n --use-conda`
after workflow/config changes. Follow repository conventions for report generation,
figure markers, the shared `scripts/html_report.py`, appendix and `rule all`.

### Source and evidence protocol

All entries are candidates pending verification. Before use, document access date,
availability, release or snapshot, license and redistribution terms, documentation,
programmatic access, quality, coverage, overlap, limitations and acquisition checksum.
Do not assume that public access grants reuse rights.

| Source | Intended use and checks |
|---|---|
| [B3DB](https://github.com/theochem/B3DB), [paper](https://doi.org/10.1038/s41597-021-01069-5) | Primary BBB labels, experimental logBB, references and curation categories |
| [PubChem](https://pubchem.ncbi.nlm.nih.gov/) | Obtain, complete and validate CID, SMILES, InChI, InChIKey and properties |
| [ISTransbase](https://istransbase.scbdd.com/database/), [paper](https://doi.org/10.1093/database/baae053) | Experimental substrates, inhibitors, transporters and kinetic parameters |
| [Metrabase paper](https://doi.org/10.1186/s13321-015-0083-5) | Complementary positive and negative transporter interactions |
| [PerMM](https://permm.phar.umich.edu/) | Separate experimental passive permeability from computational estimates |
| [ChEMBL](https://www.ebi.ac.uk/chembl/) | Complementary experimental assays and transporter bioactivity |
| [TDC](https://tdcommons.ai/) | BBB/PAMPA benchmarks; external validation only after independence and endpoint checks |

Review *Explaining blood-brain barrier permeability of small molecules by integrated
analysis of different transport mechanisms* as a methodological reference. Verify
its bibliographic details and applicability before adopting methods.

- Preserve raw records and a reversible mapping to standardized compounds. Match
  primarily by full InChIKey and CID; quarantine ambiguous, discordant or unmatched
  records. Document salts, parent structures, charges, tautomers and stereochemistry.
- Store per-observation source, record ID, DOI/PMID, species, experimental system,
  assay method and conditions, units, measurement, classification rule and evidence
  type when available. Mark unavailable metadata explicitly.
- Separate positive, negative, unknown and conflicting evidence. Absence is not
  negative. Keep substrate/non-substrate and inhibitor/non-inhibitor as separate
  questions. Do not infer BBB transport from transporter binding or activity alone.
- Distinguish passive diffusion, influx and efflux using BBB-relevant evidence
  including direction, localization and assay context. Keep experimental results,
  computational inference and unknowns separate. Never silently use predictions
  as experimental labels. Report species and assay heterogeneity.

### Execution roadmap

Phases are sequential: phase 0 requires authorization; each subsequent phase
requires acceptance of the preceding phase. Complexity is relative, not a deadline.
Each phase names its owner, learning goal, outputs and acceptance checks.

#### 0 — Environment and tracking · MLOps Engineer · Low

Set up a pinned environment, local MLflow Tracking Server with SQLite backend
and persistent artifacts. Learn how Experiments group Runs using a smoke run
separate from scientific experiments. Deliver environment locks and
`reports/tracking.md`. Verify client/UI agreement and retrieve the same run and
artifact after server restart.

#### 1 — Feasibility and protocol · Data Scientist · Medium

Audit every candidate and the reference article. Use Tags for source/version
filtering and Artifacts for permitted audit snapshots. Deliver `reports/source_audit.md`
and `reports/protocol.md`. Verify every source has an eligibility decision or a
documented blocker. Obtain approval for the initial endpoints and curation rules
before using data. Confirm the audit is retrievable by tag and run ID.

#### 2 — Acquisition and integration · Data Scientist · High

Acquire eligible B3DB and PubChem records first. Build `data/compounds.tsv`,
`data/evidence.tsv`, a source manifest and `results/linkage_qc.tsv`. Learn Dataset
Tracking by logging inputs with source, digest and context. Reconcile all raw rows
to match, exclusion or quarantine records. Verify hashes, provenance and the
dataset-to-run link; do not silently drop conflicts.

#### 3 — Chemical representation · Cheminformatics Scientist · High

Standardize and deduplicate structures under approved rules. Generate RDKit
physicochemical descriptors, Mordred descriptors, fingerprints and scaffold IDs.
Log Parameters for representation choices. Deliver feature matrices, a feature
dictionary and `results/structure_qc.tsv`. Verify reproducible IDs, dimensions,
missingness, duplicate groups and invalid structures. Exclude outcome-derived
features; fit data-dependent transformations inside training folds only.

#### 4 — Binary baseline · ML Scientist · Medium

Approve and freeze validation, selection and holdout access rules before fitting.
Create split manifests. Train dummy and logistic regression baselines in
`bbb_classification`. Learn Metrics and selective scikit-learn Autologging by
comparing logged parameters and scores with `results/baseline_metrics.tsv`.
Reproduce validation scores, inspect class balance and verify no holdout access.

#### 5 — Comparison and calibration · ML Scientist · High

Compare representations and algorithms using parent Runs for configurations
and Nested Runs for folds. Learn to compare runs on identical splits within and
across experiments only where endpoints and metrics are comparable. Deliver
`results/model_comparison.tsv`, calibration plots and leakage checks. Verify fold
aggregation, freeze the selected pipeline and thresholds using development data,
and keep the independent test sealed until final evaluation.

#### 6 — Additional targets · Data Scientist → ML Scientist · Very high

The Data Scientist integrates eligible supplementary evidence and produces
`results/label_coverage.tsv` and a per-target feasibility decision. Before training,
obtain human approval of numerical minima for known positives/negatives, distinct
scaffolds per class, fold support, evidence quality and acceptable uncertainty.
For logBB assess sample size, range and measurement comparability separately.
Report overlap, conflicts and coverage by source, species and assay.

The ML Scientist trains only eligible targets. Use `logbb_regression`,
`passive_permeability`, `influx_transporters` and `efflux_transporters` as needed.
Learn to trace target-specific datasets, masks and runs. Verify that unknown and
unresolved labels contribute neither loss nor metrics. Prefer independent models
when joint training lacks support. Label proxy endpoints explicitly. Deliver
per-target validation tables or documented reasons to defer.

#### 7 — Final evaluation, registry and inference · MLOps Engineer · Medium

The ML Scientist evaluates frozen candidates once on the independent test under
the approved protocol. The MLOps Engineer packages preprocessing and prediction
with a Model Signature and Input Example. Learn Model Registry versions and
aliases by registering eligible models, resolving an alias, loading the exact
version and reproducing predictions. Deliver `docs/inference.md`, final metrics
and a version manifest. Check invalid inputs, abstention and probability parity.
Do not use test results to retune or silently promote a model.

#### 8 — End-to-end reproduction · MLOps Engineer · High

Complete the Snakemake workflow and self-contained `reports/report.html`.
Use `integrated_prediction` to link constituent runs, pinned model versions and
the final inference contract. Verify a clean rebuild from frozen inputs, report
lineage, registered inference and expected no-op dry run. Reproduction must not
reopen model selection or automatically move aliases. The orchestrator integrates
the review and closes the handoff. Populate the README only from actual results.

### Validation and risk controls

- Compare random and scaffold splits with grouped duplicates. Audit structural
  similarity, shared publications, source overlap and leakage from outcomes.
  Use appropriate grouped cross-validation and nested tuning where necessary.
  Fit imputation, scaling, feature selection, balancing and calibration without
  validation/test leakage. Record seeds and split IDs.
- Report ROC-AUC, PR-AUC (specify estimator), MCC, F1, sensitivity, specificity,
  confusion matrices, calibration curves and Brier score. Report per-class and
  micro/macro multilabel metrics on observed labels, with support and uncertainty.
  For regression report MAE, RMSE and R². Flag undefined metrics.
- Assess interpretability, applicability by chemical similarity to training data,
  and abstention for low confidence or out-of-domain inputs. Approve thresholds
  using development data and report coverage versus error. Missing models or
  abstentions must never produce fabricated zero probabilities.
- Control API failures, changing releases, feature costs, dependency drift and
  tracking storage loss with immutable manifests, caching, pinned locks, bounded
  computation and tested recovery. Record Git commit and dirty state, config hash,
  environment lock, data hashes, parameters, metrics, artifacts and model versions.

### Decision and session log

Append entries; do not overwrite historical approvals. Update **Current handoff**
above after each session, including blockers and the next permitted action.

| Date | Decision or event | Status / evidence |
|---|---|---|
| 2026-12-18 | User specified `BBB_permeability/`, local memory, empty README until results, and the six-role model routing above. | Planning files created; implementation pending authorization. |
| 2026-12-18 | User authorized phase 0. Orchestrator GPT-6.3 Astra confirmed Conda and DATA, added required empty directories and local state exclusions. | MLOps: `opencode/deepseek-v4.1-flash-free#high` (medium unavailable; low/high/max offered), session `ses_d758d7462ffethyl10BbrmhqJ0`. Independent review pending. |
| 2026-12-18 | Phase 0 MLOps delivered `envs/tracking.yaml`, Linux lock, `reports/tracking.md` and `scripts/mlops/tracking_smoke.py`. No commit. | Reported 16/16 checks before and after restart, same artifact SHA-256 `d6cc52d8441b4f260b15f35792edde586554e341b277c05e40d0507624e9e83c`. Orchestrator verified health and rendered UI: Finished, correct ID, two parameters, synthetic score 1, four user tags. Reviewer `openai/gpt-6.2-sol#high`, session `ses_d757f5ccdffe4BHOwhGbVGEIOM`. |

| 2026-12-18 | Phase 0 accepted by orchestrator after independent review. | Lock matches, SQLite quick check passed, live API and disk artifact agree. Nonblocking follow-ups: preserve separate verification reports, replace assertions for optimized Python and document transient optional Assistant HTTP 500 followed by 200. Phase 1 limited to evidence and proposals. |

| 2026-12-18 | Phase 1 delegated to Data Scientist `openai/gpt-6.2-sol#high`, session `ses_d757e08ddffelgipfoOAjHfqPT`. | Source documentation, proposed protocol and MLflow audit record pending. No scientific decisions approved. |

| 2026-12-18 | Phase 1 Data Scientist delivered `reports/source_audit.md` and `reports/protocol.md`; reported matching MLflow artifact hashes and successful tag queries. | Review delegated to `openai/gpt-6.2-sol#high`, session `ses_d75752542ffejvE3Va8d5OmWGX`. B3DB expansion counts unresolved; intact BBB_Martins cannot be assumed independent. No acquisition or commit. |

| 2026-12-18 | Independent reviewer verified original audit artifacts and traced the base B3DB classification blob to February 2021. The 2025 addition is separate. | Data Scientist asked to correct Figshare comparison, pin base TSV, specify evidence units, identity fields and C transfer-only proposal, and log a new revision. User approval pending. |

| 2026-12-18 | Data Scientist revised both documents. Orchestrator verified the revised decision table and local SHA-256 hashes against the v2 handoff. | `B3DB/B3DB_classification.tsv` at `75dab1cc607bb7a03f3de5c576cffd223e767844` proposed, separate 2025 file excluded from proposal. MLflow v2 links to preserved v1 via `supersedes_run_id`. Human decision pending; no acquisition or commit. |

| 2026-12-18 | User authorized proceeding after the five recommendations and feature discussion. Orchestrator accepts phase 1 and opens phase 2 under protocol v2. | Base B3DB TSV only, published benchmark labels A+B primary, C frozen transfer only, D audit only. PubChem identity fields only; quarantine ambiguous/unmatched/discordant identities. No intact BBB_Martins as independent test. Preserve provenance and avoid mixing endpoint definitions. Feature comparisons deferred to later phases. |

| 2026-12-18 | Phase 2 scope recorded in `reports/decisions.md`. Data Scientist (`openai/gpt-6.2-sol#high`) owns acquisition and linkage workflow; MLOps (`opencode/deepseek-v4.1-flash-free#high`, no medium) prepares tracking script with synthetic fixtures in parallel. | Same specialist sessions as above. Integration, real dataset run, QC and independent review pending. |

| 2026-12-18 | MLOps delivered `scripts/mlops/track_datasets.py` and `reports/dataset_tracking.md`. Snakemake 9.24.0 `script:` test with isolated temporary loopback MLflow passed. | Synthetic run `71816a316edb4605a650e00e68206921`: 9/9 input hashes recovered after restart. Test server stopped. Not a live dataset run. Await acquisition handoff before integrating the tracking rule. |

| 2026-12-18 | Data Scientist reconciled 7,807 benchmark rows. Orchestrator integrated Snakemake tracking and verified 14/14 live hashes via REST, final dry run clean. | Initial A+B: 1,842/3,416 positive rows and 450/1,263 negative rows matched. Reviewer `openai/gpt-6.2-sol#high`, session `ses_d75546e5bffeL8RT6dJHXPMUX4`, confirmed reconciliation but flagged differential retention, name/structure issue 3926, related B/C records 1280/6110 and cache replay risk. Data Scientist assigned offline replay fix. No commit or phase 3. |

| 2026-12-18 | Phase 2 Data Scientist protected frozen replay using a persistent manifest, reported seven passing fixture checks and zero HTTP requests on linkage rerun. | Orchestrator refreshed MLflow and verified all 14 hashes against disk; only three acquisition scripts changed between runs. Snakemake dry run clean. Scientific review open; no agents running, no commit. |

| 2026-12-18 | User requested immediate commit, push and pause. | `32c5cee` pushed to `origin/main` (27 files, staged whitespace check clean). Record-level exports and raw inputs remain local. No active agents. Await user authorization before the proposed 2B audit. |

| 2026-12-18 | User requested continuation. Phase 2B diagnostics authorized; no changes to cohort rules. | Data Scientist `ses_d746cac55ffeHswOswAu2Vf8ZC` and Cheminformatics Scientist `ses_d746cac49ffe1pf7wyYsGs2PYA`, both `openai/gpt-6.2-sol#high`. Orchestrator integrating QC rules and MLflow. |

| 2026-12-18 | Phase 2B rules executed; 20/20 live hashes verified in `07f7008dd9414df38a15df8242daf750`, original data unchanged, final dry run clean. | 1,556 A+B graph-matched stereo quarantines; 526/1,395 C records share primary connectivity. Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d746549b2ffeOZLHUcz1Xyr91e` pending. |

| 2026-12-18 | Phase 2B diagnostic accepted. Reviewer independently confirmed four TSVs and 1,556 primary graph and InChI matches. | R16 Gao and R10 Miao article bodies do not resolve 3926; supplement review pending. User decisions needed before inclusion changes or phase 3. No commit. |

| 2026-12-18 | User approved proceeding with both cohorts, quarantine of 3926, related-form grouping and FS01/04/05/07. Orchestrator recorded scope and initial audit results in decisions and README. | Phase 3 delegated: Cheminformatics `openai/gpt-6.2-sol#high` session `ses_d746cac49ffe1pf7wyYsGs2PYA`; MLOps `opencode/deepseek-v4.1-flash-free#high` (medium unavailable) session `ses_d74601df9ffedxqgTNyPJkBSt1`. Integration pending. |

| 2026-12-18 | MLOps delivered `scripts/mlops/track_features.py` and `reports/feature_tracking.md`, 9 synthetic inputs verified after restart. | Orchestrator added live upstream run validation and removed misleading synthetic experiment tag. Real workflow integration pending feature handoff. |

| 2026-12-18 | Phase 3 generated 5,242 distinct structures (2,291 strict within 3,847 expanded plus 1,395 C). Tracking receipts under `logs/features/`. | Dataset run `1682decc29aa4b91a43ecc95cd0e91d8`; experiment 4 FS01 `1af33a2626b841138812c30f89924ac1`, FS04 `fa2aa207b5b24ee58d0d5dd26bfb6e24`, FS05 `e11e4712fe8c489896a20cb01f716639`, FS07 `d8707a805ca04c81a115ee4c49535ef8`. REST dimensions and hashes agree with QC; dry run clean. Reviewer `openai/gpt-6.2-sol#high` session `ses_d7455bcf8ffe1L85OCodQZsFpK` pending. No training. |

| 2026-12-18 | Independent review and orchestrator accepted phase 3. | 137 incomplete tautomer groups; guard identical vectors across representations even when connectivity differs. Opposing labels must not be merged. C remains internal transfer only. Phase 4 pending human approval. |

| 2026-12-18 | User authorized the phase 4 baseline comparison. Scope recorded in `reports/decisions.md`. | ML Scientist `openai/gpt-6.2-sol#high` session `ses_d744f42dcffep5miEtXI1xm6iX` preparing splits only. MLOps `opencode/deepseek-v4.1-flash-free#high` (medium unavailable), session `ses_d74601df9ffedxqgTNyPJkBSt1` preparing nested tracking on synthetic data. Review feasibility before fitting. |

| 2026-12-18 | ML Scientist generated reproducible manifests: 1,832 development, 459 held out, no fits. | Pre-fit SHA-256 development `4c497cfd7210e9cc2d0bf7a73627ea883823bf4d7940309595f3818571d21b34`, holdout IDs `5d8e6f0bbef00a0a722ed5bba4343037931d88f82628694e6341d56414b500f3`. Reviewer `openai/gpt-6.2-sol#high` session `ses_d74498030ffeePliuqFpoGQkZP` checking split gate. |

| 2026-12-18 | Independent reviewer accepted 441 split checks. ML Scientist preparing fit script and settings; orchestrator drafted comparison and workflow wiring. | 151 holdout rows in a single scaffold component. No study independence. Await specialist files before full workflow validation; no scientific fits yet. |

| 2026-12-18 | MLOps helper delivered; synthetic nested runs verified. | MLflow 3.18.1 sklearn autolog still logged training metrics and plots despite restrictions. Use explicit parameters and OOF metrics with autolog disabled. Development hash matches. Await ML Scientist integration. |

| 2026-12-18 | Phase 4 pilot and full grid ran on development folds. Orchestrator verified 24 parents, 120 children and four downloaded aggregate artifacts; final dry run clean. | Experiment 5 summary `5ef26d2706a34ef0a7dc12cc219f8005`. Scaffold FS07 logistic Brier 0.1213 vs prior 0.1576; no test evaluation. Independent post-fit review requested in `ses_d74498030ffeePliuqFpoGQkZP`. No commit. |

| 2026-12-18 | Phase 4 accepted after independent recomputation of 144 metrics rows and 24 pooled summaries. | FS07 logistic beat prior in all five scaffold folds, not every representation in every fold. No external claim or final selection. Changes since `32c5cee` remain uncommitted. |

| 2026-12-18 | User requested commit, push and phase 5 start. `091d5c1` pushed. | ML Scientist `openai/gpt-6.2-sol#high` session `ses_d744f42dcffep5miEtXI1xm6iX` assigned paired conditional Brier intervals; workflow integration drafted. Baseline target dry run unchanged. No test access. |

| 2026-12-18 | Phase 5 first step ran on 987 components, 1,832 development rows, 5,000 paired draws. | `5eaf9b0695f242648d507633ebd48761` verified artifact bytes and all eight deltas; dry run clean, no refits. FS01 and FS04 intervals include zero. Independent review pending. |

| 2026-12-18 | Phase 5 checkpoint `a9bf8be` pushed to `origin/main`. | Paused at quota boundary; no active agents. Resume with independent bootstrap review. |

| 2026-12-19 | User resumed. Orchestrator restarted loopback MLflow, verified `5eaf9b0695f242648d507633ebd48761` artifact against disk, frozen development hash and clean dry run. | Bootstrap review `openai/gpt-6.2-sol#high` session `ses_d71f13df4ffe95ZTMPNtTE3ATV`; isolated CPU comparison environment preparation `opencode/deepseek-v4.1-flash-free#high` (medium unavailable), session `ses_d71f0a7f9ffeVHdTwaaCx2cHkx`. |

| 2026-12-19 | Independent reviewer reproduced the eight comparisons. FS05 interval crosses zero with an alternate seed. Orchestrator bound all 15 inputs to reference SHA-256 values and verified swapped FS01/FS04 predictions fail. | Restricted bootstrap replay `fdf7798f84f243adbde4bff01c5d1fb3` reproduced `a9bf8be` and the MLflow artifact byte for byte. Final dry run clean. No refitting or test access. |

| 2026-12-19 | `bbb-comparison` prepared by MLOps. Synthetic CPU XGBoost and SHAP tests passed; orchestrator verified installed package list matches Linux lock. | No new scientific fits. Awaiting nested CV approval. |

| 2026-12-19 | User approved nested comparison. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d744f42dcffep5miEtXI1xm6iX` preparing grouped tuning and calibration. | Orchestrator added nested evaluation and comparison rules/scripts. Syntax checks passed; dry run awaits `config/nested.yaml`. Next: rerun dry-run, verify pilot and proceed with development only. No new model fits yet. |

| 2026-12-19 | Verified RF/FS01 pilot `2569f790e1eb4c50ba3b7d1f4aa4621a` and 5 child searches. Remaining grid launched with four workers, restricted rules, log `logs/nested_grid.log`. | Shell `sh_28e2e06ef001Rwy7es7wSg0Mc2` still running at handoff; do not launch twice. Reviewer `openai/gpt-6.2-sol#high` session `ses_d71b6594cffeWnhiNciSK5flxv`. See `reports/nested_validation.md`. |

| 2026-12-19 | Reviewer confirmed grouped search/calibration isolation, flagged replay DAG and provenance checks. | Orchestrator added DAG guard and `verify_nested.py`; pilot verification passed. Existing grid was launched with upstream rules disabled; do not edit running fit code or duplicate work. |

| 2026-12-19 | Grid completed. Recomputed all 96 rows from OOF, checked run provenance, frozen manifests and three aggregate artifacts against MLflow run `9e7b4902bc344632ab2bd91cd944b4bc`. Dry run clean. | SVM FS05 Brier 0.1092, Extra Trees FS04 0.1094. Both had worse specificity than logistic FS07 at 0.5. Reviewer follow-up pending; test sealed. No commit. |

| 2026-12-19 | Independent reviewer reproduced all 96 rows and 16 exploratory intervals. Orchestrator accepted the development comparison. | 13/16 lower Brier than logistic FS07, five intervals below zero. No final selection or threshold changes. No active agents; phase 5 changes uncommitted. |

| 2026-12-19 | User approved calibration diagnostics only. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d744f42dcffep5miEtXI1xm6iX` preparing numerical helper. | Orchestrator prepared workflow, lineage checks and plots. Initial dry run awaits `calibration_metrics.py`; verify field names before execution. |

| 2026-12-19 | Ran calibration only, verified all three artifacts against MLflow `39e469cf200e405497c1163a74c22618` and clean dry run. | Lowest ECE10 RF/FS04, lowest log loss Extra Trees/FS04, lowest Brier SVM/FS05. ECE ranking changes with bin count. Reviewer `ses_d71b6594cffeWnhiNciSK5flxv` pending. |

| 2026-12-19 | Independent review accepted all 24 diagnostic rows and 240 bins. | Seven wrong endpoint probabilities across five procedures; epsilon 1e-15 for log loss/logits only. Largest absolute binning residual 0.00217. No refits or test access; phase 5 changes since `a9bf8be` uncommitted. |

| 2026-12-19 | User requested saving and continuing. Pushed `e33ccca` to `origin/main`: 23 files covering nested CV, replay safeguards and calibration. | Matched sensitivity scope: SVM FS05, Extra Trees FS04, RF FS04, logistic FS07, same strict development evaluation rows. Start with per-fold leakage checks; no new fits yet. |

| 2026-12-19 | Sensitivity protocol committed and pushed as `d961cc5`. Quota reached 13%; paused per user instruction. | No active agents. Resume with eligibility audit only after user authorization. No new training or holdout evaluation. |

| 2026-12-19 | User resumed with 100% quota. Orchestrator confirmed clean `d961cc5`, live MLflow, frozen development, holdout IDs and feature input hashes. | Cheminformatics `openai/gpt-6.2-sol#high` session `ses_d70cbf77affeW1lPmnGSiM4p1a` assigned `audit_expansion.py`. Workflow and tracking prepared. Dry run awaits script. No new fits. |

| 2026-12-19 | Eligibility run `d376977fa4c84eccbf2328335c3a7c3a`: 432 additions eligible in five folds, 819 in four and 305 in none, including 107 bridging records. Dry run clean. | Reviewer `openai/gpt-6.2-sol#high` session `ses_d70c55e46ffeLWKHkcwSjxiWRZ` checking gate. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d744f42dcffep5miEtXI1xm6iX` preparing fit script only. |

| 2026-12-19 | Reviewer confirmed removal of all 107 bridge additions prevents cross-partition paths. | Orchestrator prepared matched workflow and comparison code. Audit target dry run clean. Full dry run and fitting await ML Scientist handoff. |

| 2026-12-19 | Logistic pilot `d0d32a6724b54af6bc050c443ed2aa34` and remaining matched grid completed. Comparison `483d33a62040459a89695583d52446f2`: only logistic had lower observed Brier; all four intervals include zero. | Verified 4 parents, 20 children, 3 aggregate artifacts byte-for-byte, both split hashes and clean dry run. Updated README and `reports/expansion.md`. Independent post-fit review requested from `ses_d70c55e46ffeLWKHkcwSjxiWRZ`. No test evaluation. |

| 2026-12-19 | Independent reviewer reproduced all 24 metrics rows and four intervals from eight OOF files. Orchestrator accepted the exploratory sensitivity comparison. | Outer validation identical; 53–61% of strict training rows changed inner folds after alignment. Documented retuning caveat. No active agents, no final selection. Changes since `d961cc5` uncommitted. |

| 2026-12-19 | User requested saving all progress. Orchestrator committed and pushed `df4007e` to `origin/main` (11 files, staged whitespace check passed). | Audit, training, comparison, workflow, aggregate results and documentation saved. No active agents. Await approval for applicability diagnostics; test remains sealed. |

| 2026-12-19 | User authorized development-only applicability diagnostics. Restarted loopback MLflow and verified calibration artifact hash. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d7074ab79ffeDAvbbhJnc46KqN` assigned numerical helper. | Orchestrator prepared config, report rule, tracking and documentation. Full run and independent review pending. |

| 2026-12-19 | Applicability run `ab326eee78c64434ab5f33a01b86c457` finished. Verified all three artifacts, source links and clean dry run. Median nearest training Tanimoto 0.419. | SVM confidence ≥0.80 retained 1,453 structures, only 215/359 negatives. Reviewer `openai/gpt-6.2-sol#high` session `ses_d707252a6ffevoJfNtZgJrtXuV` pending. Changes since `df4007e` uncommitted. |

| 2026-12-19 | Independent review reproduced 96 coverage rows and 24 band rows using 1,342,488 cross-fold pairs; round-trip precision did not affect classifications or inclusion. Orchestrator accepted descriptive diagnostics. | Corrected terminology in `reports/applicability.md`. No active agents. No operational threshold approved. Changes since `df4007e` uncommitted. |

| 2026-12-19 | User authorized proceeding with the joint abstention investigation. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d706da2e0ffeQP4oTzfj2i4pN8` assigned evaluation helper. | Orchestrator prepared grid, workflow, MLflow checks and documentation. Applicability target dry run clean. Execution and independent review pending. |

| 2026-12-19 | Joint grid `301ccd0bf6cc474c8e2ae349f87c917f` finished. 144 pooled and 720 fold rows. Controls, totals, artifact hashes and no-op dry run passed. 97/100 active pairs had lower negative coverage. | Reviewer `openai/gpt-6.2-sol#high` session `ses_d706b5b43ffenCZL09MKnQtCWG` pending. No cutoff selected, no refits. |

| 2026-12-19 | Reviewer reproduced 144 pooled rows, 720 fold rows and 48 controls. Orchestrator added both unfiltered control checks and accepted the exploratory analysis. | Restricted replay `611e31eb4eaa4075a24ffb5878dd1ba0` produced identical TSV hashes, final dry run clean. No active agents. Applicability and abstention changes since `df4007e` uncommitted. |

| 2026-12-19 | User approved exploratory predicted-class confidence minima. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d7049a61cffeEla216RO3Kruo3` assigned the helper. | Orchestrator prepared workflow, controls, documentation and tracking. Symmetric target dry run clean. Execution and review pending. |

| 2026-12-19 | Asymmetric run `4c2e98e4fb2041cc93a6c38d2066ee69` finished. Verified 864 pooled and 4,320 fold rows against symmetric controls and class-specific counts; both artifacts verified, dry run clean. | Of 360 lower negative minima, 356 gained true negatives and 302 added false negatives. Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d7047cb6effe49CpqU7NG1T4zG` pending. No adoption or test access. |

| 2026-12-19 | Independent reviewer reproduced 864 pooled and 4,320 fold rows including 864 controls. Orchestrator accepted the exploratory analysis. | Lower negative coverage in 676/720 asymmetric pooled cells. No operating point adopted. No agents active. Applicability and both abstention analyses since `df4007e` remain uncommitted. |

| 2026-12-19 | User approved interpretability. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d70456d00ffeum0CR9e3CXu6Uu` assigned linear SHAP replay. | Prepared `interpretation` rule with 1e-8 probability tolerance; dry run schedules only interpretation. No saved fitted estimators in the previous evaluation workflow. |

| 2026-12-19 | Interpretation `4449750cc58c4b52845817eeba72e7a9` verified both MLflow artifacts. 2,060 SHAP rows, zero OOF deviation, maximum reconstruction error 1.9984e-15. Dry run clean. | Four-model error profiles and logistic SHAP await independent review. No holdout scoring, operating point or final selection. No agents active. |

| 2026-12-19 | `45c6bb5` pushed to `origin/main`, 23 files, whitespace check clean. Applicability and abstention reviewed; interpretation pending review. | Paused with 15% remaining to avoid crossing the stop threshold during delegation. No agents active. |

| 2026-12-20 | User resumed at 95% quota. Clean `45c6bb5`, no-op dry run and unchanged development digest. Restarted MLflow; verified both interpretation artifacts and source hashes from `4449750cc58c4b52845817eeba72e7a9`. | Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6d26f81effe69I9OCyxMm4hwX` checking linear SHAP and errors without new scientific fits. |

| 2026-12-20 | Reviewer reproduced all 192 profiles and checked centered logits within 8e-12. Absolute fold bases not independently reproduced. Accepted linear SHAP and error profiles. | Cheminformatics Scientist `openai/gpt-6.2-sol#high` session `ses_d6d23f8bcffeo2zu0LraCx9l0L` assigned Morgan mapping. Orchestrator prepared workflow and tracking. Existing interpretation dry run clean. |

| 2026-12-20 | Morgan mapping `9beb58fe17aa489bab2d5f15ac131ea7`: 2,038 active bits, 1,994 with multiple sparse identifiers, 214 with within-structure collisions. All 12 leading bits shared. Verified artifacts and clean dry run. | Reviewer `openai/gpt-6.2-sol#high` session `ses_d6d1e9cbfffeLIV53a1aqK2mLM` pending. Methods and interpretation in `reports/interpretation.md`. |

| 2026-12-20 | Independent reviewer reproduced all 2,048 bit rows, 80 examples and plot values. Accepted the descriptive mapping. | Explicit numeric tie-break in tracking; restricted replay `c33503210acf464ab291cb0ca97a2b0d` reproduced both tables and PNG byte-for-byte. Clean dry run. No active agents. Changes since `45c6bb5` uncommitted. |

| 2026-12-20 | User approved nonlinear interpretation. ML Scientist `ses_d6d1b2959ffe1DzuO3vQCsUFLE` assigned tree SHAP and calibrated SVM permutation. Cheminformatics `ses_d6d1b2944ffefIFBekjYiThycV` assigned MACCS dictionary, both `openai/gpt-6.2-sol#high`. | Verified all 15 model settings and parent provenance. Prepared workflow, replay and summary scripts. Original Morgan dry run unchanged. Execution and independent review pending. |

| 2026-12-20 | MACCS dictionary generated with RDKit 2026.09.3. All 167 columns and structure counts matched FS04 on the 1,832 development rows. | Remaining targets: `nonlinear_replay nonlinear_summary` followed by independent review. |

| 2026-12-20 | `b8af49f01278453993b770fdfc0d4601`: 15 fixed-settings replays with zero OOF error, max TreeSHAP residual 1.78e-15, 334 tree and 2,048 SVM rows. Five artifacts verified; no-op dry run. | Top-ten overlap 8 keys for forests, 2 Morgan bits for SVM/logistic. Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6d158d6effeSl05LW6g8IZaoe` pending. |

| 2026-12-20 | Independent reviewer verified archived replay evidence, 987-component isolation, MACCS dictionary, plot and fold-weighted means. Synthetic SVM permutation discrepancy ≤2.53e-16. Orchestrator accepted descriptive interpretation. | No scientific refits by reviewer. Aggregate artifacts cannot recover per-row SHAP or individual permutation draws. No active agents. Changes since `45c6bb5` uncommitted. No model selected or test evaluation authorized. |

| 2026-12-20 | Interpreted “aim” as assent to consolidation only. ML Scientist `openai/gpt-6.2-sol#high` session `ses_d6d10adc1ffeJPtQ51HuvtigdH` summarized trade-offs. Shortlist `47126018f7314e8c9b215ea0e1a502be` verified both artifacts and all three original reference contrasts. Dry run clean. | Direct SVM minus Extra Trees Brier −0.000189, CI [−0.006699, +0.006350]. Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6d0f4ddffferwJwOABqePmLi9` pending. No selection or test access. |

| 2026-12-20 | Independent reviewer reproduced four rows and six contrasts (max discrepancy 1.3e-17). Fixed historical validation for either reference order. Replay `0f9b7d20aa674a5d8c48b4a0e1fde269` reproduced both TSV hashes. Dry run clean. | User explicitly selected SVM / FS05 as primary. Recorded in README and decisions. No operating policy, final fit, test access or promotion. No active agents. Changes since `45c6bb5` uncommitted. |

| 2026-12-20 | User approved strict SVM FS05 development training, grouped tuning, sigmoid only, p ≥ 0.5 positive, no automatic abstention, confidence and similarity outputs, phase 6 after freeze. | ML Scientist `openai/gpt-6.2-sol#high` session `ses_d6d0adfb8ffeIoF3Yogt3E07lP` assigned training helper. Orchestrator prepared policy and guarded explicit `freeze_binary` rule. |

| 2026-12-20 | One-time freeze `7853e08e5aa94d819c40f46e3a4d4420`: C=1 gamma=0.01, 1,832 strict development rows, 987 components. Verified serialized probability parity and remote bytes on loopback MLflow. Default dry run clean. | Manifest `results/binary_freeze.tsv`. Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6d0725f6ffeHGajzSYuhmIcsA` pending. Do not repeat training. |

| 2026-12-20 | Checkpoint `f50d008` pushed to `origin/main`, 28 files. Model stays local and in MLflow. | 17% quota left at checkpoint. Resolve outstanding independent review and recheck quota before delegating phase 6. |

| 2026-12-20 | Reviewer approved freeze after checking hashes, fit records and policy. Orchestrator accepted phase 5. Reviewer did not deserialize or refit. | At 15% quota boundary paused before phase 6 delegation. Authorized next step: transport and logBB evidence feasibility only, no new endpoint rules or model training. |

| 2026-12-20 | User resumed phase 6 at 99% quota. Confirmed `f50d008`, MLflow and frozen estimator hash. Data Scientist `openai/gpt-6.2-sol#high` session `ses_d6c113dbaffe5PhaDFIFcbNR9o` assessed source metadata only. | `reports/phase6_feasibility.md` proposes a logBB pilot. No new dataset ingested. Regression file and primary evidence require approval. |

| 2026-12-20 | Orchestrator ran `evidence_inventory` (`2781046f00b74692af5549e1456bab49`), 484 numeric aggregates across 318 components, no individual assay metadata. Source hashes, artifact and no-op dry run verified. | Independent inventory review `openai/gpt-6.2-sol#high` session `ses_d6c0ee790ffeMCieCSBrL6O31r` pending. |

| 2026-12-20 | Reviewer reproduced inventory and found 32/34 numeric reference tokens in every fold. User approved acquisition and development-only audit of the pinned regression TSV. Verified 1,058 record IDs and SHA-256 `1be4e33ab1fa1d99897541b6e0a9a00cd6061cf970a36dc838e640407735eba1` including offline replay. | Cheminformatics `openai/gpt-6.2-sol#high` session `ses_d6c0d18fdffeT1OOOZxeZz0stM` assigned structural linking. Orchestrator prepared comparison workflow. No training or primary source retrieval. |

| 2026-12-20 | Initial comparison failed closed on pipe-delimited decimal CID lists. Corrected parser, preserving repeated IDs, missing `nan` and ambiguous IDs. Run `2ff6bded7e98490aac38a556f1a4fcc9`: 471/484 unique exact identities, equal values and references; 13 unresolved (12 with conflicting identifier candidates, one ambiguous CID). Offline acquisition replay and final no-op dry run passed. | Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6c0656c2ffe34eIX7eJXBSJ1E` pending. No additional source or training authorization. |

| 2026-12-20 | Independent review reproduced all three numerical audit tables and unresolved identity flags. Orchestrator accepted the descriptive audit. Clarified categorical field availability versus exact-match-only numerical comparison. | 34 tokens, 3,615 categorical structure–token pairs, 3,471 shared exact pairs. No active agents. Changes since `f50d008` uncommitted. Await bibliographic approval. |

| 2026-12-20 | User adopted hybrid routing and continued the literature audit. Main effort change requires UI selection. | Bibliographic mapping assigned to `opencode/muse-ember-1.1-free#high`, `ses_d6bff672bffeXNwc41dUE70hW3`. |

| 2026-12-20 | Catalog mapped 34 codes; R22 conflict retained. Reference support `fada6392c80345ca96f5b7c88b3451b0`: 111 single, 360 multiple, no-op dry run. | Data Scientist `opencode/deepseek-v4.1-flash-free#high` session `ses_d6bfd6468ffen0Si34z2Ncy1bR` screening sources; Muse tracing upstream R47 in same bibliographic session. Independent review pending. |

| 2026-12-20 | Muse traced 103 R47 references. Orchestrator reconciled title/abstract counts and limited external-validation claims to their actual scope. | Independent review `openai/gpt-6.2-sol#high` session `ses_d6bf9b6bcffexhCfozeY19XbNR` started. Review the separate 34-source screen on delivery. |

| 2026-12-20 | Reviewer confirmed the catalog, MLflow support table and seven DOI overlaps. Corrected blob, review type, sampling and lineage claims; added seven PMIDs (at least 100/103). R22 remains disputed. | Await the separate DeepSeek screen and independent review. No new fits or eligibility decisions. |

| 2026-12-20 | DeepSeek delivered `data/reference_screen.tsv`; 34/34 codes, 27 secondary models, 4 species/group mentions, 6 equilibrium definitions and no confirmed structure-specific sampling times. Updated README and feasibility note. | Reviewer `ses_d6bf9b6bcffexhCfozeY19XbNR` checking screen. Recommend deferring regression. No eligibility changes. |

| 2026-12-20 | Independent review confirmed source totals. Corrected R3 combined vs in-vivo denominators and R18 modeling split, matrix and equilibrium interpretation. Accepted descriptive literature screen only. | No active agents. Phase 6 changes since `f50d008` uncommitted. Await approval for R47 record-level tracing. |

| 2026-12-20 | User lowered the five-hour stop threshold from 15% to below 10% and approved R47 tracing. | 22% at resumption. Scientific eligibility and fitting remain pending. |

| 2026-12-20 | Original supplement archive verified after repeat HTTP 403; frozen under `phase6-r47-v1/raw`. `openai/gpt-6.2-sol#medium` session `ses_d6beddabbffeE006vgnsEWI0Q6` owns structural links. | First dry run lacked the pending script; subsequent dry run scheduled only trace_supplement, trace_sources and all. Execute restricted workflow after handoff. |

| 2026-12-20 | Restricted trace run `76de94cfb2b842ae8c379d0435f9b28b`, artifacts verified, default dry run clean. 53 exact links, 2 masked InChI-only, 15 references, 8 plasma labels. | DeepSeek High `ses_d6beb852cffeqlPae845GL04I8` tracing conditions. Independent review of links and conditions pending. |

| 2026-12-20 | Proactive checkpoint at 10%. Both agents interrupted after linkage delivery, before conditions delivery. `fcf9460` pushed, Git clean. | Git whitespace check flagged intentional final empty TSV fields in reference_support; remaining checks passed with blank-at-eol disabled. Resume from supplement_sources.tsv and /tmp/opencode/r47_pubmed.json if available. |

| 2026-12-20 | Resumed at 95%. Git clean `fcf9460`; restarted local MLflow and verified both trace artifacts, dry run clean. Temporary abstract cache absent. | Data Scientist `opencode/deepseek-v4.1-flash-free#high` session `ses_d6afc48d3ffeBAjgYxAGHSf2Cq` screening 15 reports; independent reviewer `openai/gpt-6.2-sol#high` `ses_d6afc48bcffeBzKzV6UmWZQKiP` checking linkage. Orchestrator traced nine identifiers in papers 100–103. |

| 2026-12-20 | Independent linkage review passed. Added automatic QC reconciliation (four checks) and replayed `trace_sources` only: `708530e55c554b66a5fc61f2b0182f49`, unchanged results, dry run clean. | Ten identifier leads including reference 46; no record-level assay eligibility established. |

| 2026-12-20 | Data Scientist delivered `data/r47_conditions.tsv`. Checked 15/15 IDs, PMIDs, DOIs and coverage. Corrected reference 46 panel size and reference 103 collection times from Table 3 footnote a. | Final conditions review requested from `ses_d6afc48bcffeBzKzV6UmWZQKiP`. No training, inclusion changes or holdout access. |

| 2026-12-20 | Independent review confirmed 15 mappings and ten primary identifier matches. Corrected refs 48, 89, 91, 98, 100 and 101. Ref 98 adds a secondary lead (PMID 19630403); 42 without confirmed individual leads. No specific source measurement verified. | Accepted descriptive R47 audit only. No active agents. Test sealed. |

| 2026-12-20 | User approved deferral of experimental logBB and continued with transport feasibility. | Data Scientist `opencode/deepseek-v4.1-flash-free#high` session `ses_d6af0d3a1ffe2fhByGTX5CyMij` screening transporter metadata; bibliographic researcher `opencode/muse-ember-1.1-free#high` session `ses_d6af0d38cffekplHyCo4CY7bh9` screening passive assays. No new compound data or models approved. |

| 2026-12-20 | Reviewed 48 transport-source statements and passive proxy metadata. AID 1845228 is a distinct PAMPA-BBB subset, 438 SIDs / 437 CIDs, class count excess one. | Independent reviewer `openai/gpt-6.2-sol#high` session `ses_d6aed9c41ffee0oaT9t2RxmFd2` pending. No record access. |

| 2026-12-20 | Independent review confirmed published counts and metadata hashes. Fixed OCT1 attribution, rights, PerMM calculation scope and PAMPA-GIT distinction. Separated paper classes and PubChem activity fields. Verified sums 2010/1339/10616 and CID excess one. | Accepted metadata screen. No active agents. No AID record acquisition, labels or fitting. Changes after `fcf9460` uncommitted. |

| 2026-12-20 | User approved AID 1845228 local audit. DeepSeek High `ses_d6ae9bf1affeqpO52KqpTvpMjZ` screened terms, NCGC redistribution unresolved. Verified three source hashes and local replay. 28 shared CIDs before graph checks; repeated CID outside development. | Cheminformatics Sol Medium `ses_d6ae8faffffexOsCIBPHzcLxHu` assigned linkage. Initial dry-run argument order corrected; full dry run scheduled only linkage, audit and all. |

| 2026-12-20 | AID 1845228 `5ba5c565c36c47d6ac3b245ebea3bdca`: 28 exact (19 active, 9 inactive), 27 scaffolds, four single-class folds, 410 masked. Artifact verification, offline fetch and no-op dry run passed. | Independent Sol High `ses_d6ae50b43ffedbvWKxpD0n4FE3` pending. Recommend deferring intersection model. |

| 2026-12-20 | Independent reviewer reproduced both AID 1845228 tables, snapshot hashes, 410 masked SIDs and 28 exact matches. Synthetic edge cases and all three MLflow artifacts verified. | Accepted descriptive audit only. Await next scope decision. Quota 16%; no training, holdout access or redistribution of records. |

| 2026-12-20 | User approved the assay-wide feasibility audit for later and requested save and pause. Published `b16076b` to `origin/main` (18 files, staged whitespace check passed). | Expanded audit not started. Last quota check 14%. No training or test access. Retain raw records and MLflow locally. |

| 2026-12-21 | Resumed documentary acceptance as GPT-6 Astra. User requested medium effort for future model delegations. | Corrected ABCB1-specific CSV claims and bounded missing-field claims to schema. Accepted existing independent documentary review. MLflow restarted; three PAMPA hashes and both whitespace checks passed. Quota 89%. Prior nine staged files preserved; checkpoint remains uncommitted at `b16076b`. ABCB1 deferral or provenance-recovery decision pending. No agents or scientific runs. |

| 2026-12-21 | User authorized limited ABCB1 provenance search. | Data Scientist `openai/gpt-6.2-sol#medium`, session `ses_d6565b58fffeVpQ9hQc0fkugmm`. DeepSeek lacks medium effort. Ten documentary sources and two archive services maximum. Output and independent review pending. No record acquisition or outcome access authorized. Quota 85%. |

| 2026-12-21 | Accepted bounded ABCB1 documentary search after independent medium-effort review. | Archived v1.0/v1.1 listings and manual metadata confirmed. Corrected species semantics and source counting. Arquivo.pt checks not independently reproduced. Incidental HTML results/examples excluded from conclusions. Updated search report, feasibility note and decisions. Whitespace check passed; quota 67%. No active agents. Proposed manual and two-paper methods pass awaits approval. |

| 2026-12-21 | User approved manual and two-paper methods inspection. | Data Scientist resumed in `ses_d6565b58fffeVpQ9hQc0fkugmm`, `openai/gpt-6.2-sol#medium`. Three documentary works only. Section filtering precedes display; no compound records or outcomes authorized. Output `reports/abcb1_manual_methods.md` and independent review pending. Quota 63%. |

| 2026-12-21 | Accepted and closed the manual and methods pass. | Independent medium-effort reviewer reproduced manual hashes and schema evidence. Added the `published_label` missingness caveat. Primary methods and import mapping remain unverified. No new scientific runs. Whitespace check passed; quota 46%. No active agents. ABCB1 target deferral awaits user approval. |

| 2026-12-21 | User approved ABCB1 modelling deferral. | Recorded decision in `reports/decisions.md`, README and manual review. Missing primary-method verification and import crosswalk remain the rationale. Existing documentary evidence preserved. No new model or labels. Next phase 6 scope awaits user decision. |

| 2026-12-22 | Repository standardization of this project, structure only. No analysis rerun. | Moved the 25 `docs/*.md` to `reports/`; renamed `envs/report.yaml` and its lock to `envs/bbb-report.yaml`; edited paths in README, `Snakefile`, `config/report.yaml`, `CLAUDE.md`, `scripts/reporting/bbb_report.py` and `reports/source_audit.md`. Built `reports/report.html` (2.1 MB) from accepted aggregates with `rebuild_reports.sh`; `report_inputs.tsv` and `session_info.txt` alongside. Checks: 591 files byte-identical, 0 missing, 0 broken links among 101, `snakemake -n` reports nothing to be done, `check_structure.py` finds nothing in this project. One approved data edit: the `locator` cell of row 49 in `data/transport_screen.tsv` now points to `reports/source_audit.md`. Backup `~/backup-standardize-2026-12-22/`. Scientific state unchanged: holdout sealed, `strict-svm-fs05-v1` not refitted, phase 6 open, phase 7 unauthorized. |

For each subsequent entry record date, phase, agent/model/effort, work completed,
files and commit IDs, dataset/run/model IDs, checks and outcomes, review findings,
human decisions, unresolved issues and next steps. Use “not applicable” or “pending”
where appropriate; never invent evidence.

| 2026-12-28 | Audit remediation stages 1 and 2, reporting only. No fit, no holdout access. | Orchestrator, no delegation. Stage 1 corrected report wording from the 2026-12-28 multi-agent audit (COD-101, COD-103, VIS-101, SCI-102, SCI-103): resampling count, confidence and seed now read from `config/uncertainty.yaml`, which became a report input; counts that cannot be recomputed are attributed to their dated records; the holdout is described as the most class-balanced of five candidates; the Brier ranking carries the ROC-AUC order and the multiplicity caveat; the confidence-filtered applicability panel is captioned as partly arithmetic. Stage 2 added the `single_descriptor_baseline` rule and `results/descriptor_baselines.tsv` (SCI-101): TPSA alone reaches ROC-AUC 0.7891 on the 1,832 development structures, against 0.8287 for `strict-svm-fs05-v1` and 0.8476 for the best nested combination, reproducing the audit exactly. Files: `../scripts/reporting/bbb_report.py`, `../scripts/modeling/single_descriptor_baseline.py`, `Snakefile`, `config/report.yaml`, `reports/report.html`. Checks: `snakemake -n` reports nothing to be done; no `results/*.tsv` or `plots/*.png` of the released set changed. Scientific state unchanged: holdout sealed, `strict-svm-fs05-v1` not refitted, phase 6 open, phase 7 unauthorized. |

| 2026-12-28 | Audit remediation stage 5, figure legibility only. No fit, no holdout access. | Orchestrator, no delegation. VIS-102: `plots/reliability.png` gained a three-point size legend (10, 100 and 1,000 structures) drawn with the same area rule as the data, so a point far from the diagonal can be told from a point on ten structures. VIS-103: `plots/importance_ranks.png` prints the MACCS definition from `results/maccs_dictionary.tsv` beside each key and the number of folded substructures beside each Morgan bit; `plots/morgan_collisions.png` labels each bit with the most common substructure folded into it, as a SMARTS fragment with its radius, from `results/morgan_environments.tsv`. Figure captions in `../scripts/reporting/bbb_report.py` state where the labels come from. Rerun: the MLflow server was started as `reports/tracking.md` documents and stopped afterwards; `calibration`, `nonlinear_summary` and `track_morgan_audit` were replayed in separate invocations, as the `onstart` guards require, and the report was rendered alone. Files: `../scripts/modeling/calibration_report.py`, `../scripts/modeling/nonlinear_summary.py`, `../scripts/modeling/track_morgan_audit.py`, `../scripts/reporting/bbb_report.py`, `../scripts/html_report.py` (figure alt text is now the caption), `reports/report.html`, `reports/decisions.md`. Checks: all 44 `results/*.tsv` byte-identical to the pre-stage backup `~/backup-stage5-2026-12-28/`; only the three intended PNGs changed; `snakemake -n` reports nothing to be done. Scientific state unchanged: holdout sealed, `strict-svm-fs05-v1` not refitted, phase 6 open, phase 7 unauthorized. |
