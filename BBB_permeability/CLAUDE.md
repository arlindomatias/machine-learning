# BBB permeability

Read this file before working on `BBB_permeability/`.
Update **Current state** at each handoff. Keep it short.
Append session records to `reports/history.md`. Record scientific decisions in `reports/decisions.md`.
Write files in English. Talk to the user in Brazilian Portuguese.
This file is tracked in git and public. Never put secrets here.

## Current state

Updated 2026-12-22.

- Phases 0 to 5 accepted. Phase 6 open. Phase 7 evaluation not authorized.
- Primary model: RBF SVM / FS05, chosen by the user on 2026-12-20. Frozen as `strict-svm-fs05-v1`, run `7853e08e5aa94d819c40f46e3a4d4420`.
- The 459-structure holdout is sealed.
- Deferred by the user: logBB regression, expanded PAMPA outcome audit, ABCB1 modelling.
- PAMPA identity gate accepted: zero candidates, `outcome_access=false`.
- No active agents.
- **Next:** choose the next phase 6 scope with the user.
- **Open decisions:** source eligibility, further endpoints, mechanism taxonomy, evidence thresholds, final evaluation protocol.

## Hard limits

- Never refit `strict-svm-fs05-v1`. Never evaluate, tune on or promote from the holdout without approval.
- In phase 7 use `predict_proba` for class 1 with `p >= 0.5`, not `.predict()`.
- No new fits, record acquisition or outcome access without a scope decision by the user.
- ABCB1 `action_type` counts are outcome access, not identity-only work.
- Expanded PAMPA outcome access also needs independent review and a holdout overlap check first. Keep the accepted 28-match audit.
- Never stage raw downloads, record-level exports, secrets or unrelated edits.

## Working rules

- **Quota:** check the OpenAI five-hour quota before delegating, at handoffs and during long work. Below 10%, stop work and agents safely, update this file, commit and push appropriate project changes, then pause until the user resumes.
- **Effort:** medium for specialist and reviewer delegations (user, 2026-12-21). Verify catalog support. Ask before substituting effort.
- **On resumption:** check this file, Git status, quota, MLflow health and the `phase6-pampa-v1` snapshot hashes.
- **Human approval** is required before adopting or changing endpoints, inclusion criteria, labels, mechanism classes, validation strategy, selection criteria or scope. Record the decision, date, rationale and affected outputs.
- **Phase gate:** documented outputs, passing checks, independent review, blockers resolved, orchestrator sign-off.
- **Delegation:** bounded tasks with inputs, allowed files, outputs, checks and stop conditions. No concurrent edits to shared files. Exchange paths, commits and run IDs, not chat conclusions.
- **Conflicts:** record the competing evidence, pause affected work, request review, escalate to the user. Never assume missing evidence or approval.
- Record failed checks and failed pushes explicitly.

## Team

The current assistant is the orchestrator. Reviewers use a separate session and never repair reviewed work.
Resolve model IDs in the catalog before dispatch. Record model, effort and fallback reason.
If neither model is available, ask the user.

| Role | Primary | Alternative | Responsibility |
|---|---|---|---|
| Orchestrator | GPT-6.3 Astra | GPT-6.2 Astra | Coordination, integration, acceptance, this file |
| Data Scientist | DeepSeek V4.1 Flash Free | GPT-6.2 Sol | Sources, endpoints, acquisition, curation, data engineering |
| Cheminformatics Scientist | GPT-6.2 Sol | GPT-6.1 Sol | Identity, standardization, descriptors, grouping |
| ML Scientist | GPT-6.2 Sol | GPT-6.2 Astra | Validation, fitting, calibration, interpretation |
| MLOps Engineer | DeepSeek V4.1 Flash Free | MiMo-V2.6-Flash Free | Environments, tracking, registry, workflow |
| Bibliographic Researcher | Muse Ember 1.1 Free | Ask user | Citations and primary reference trails |
| Independent Reviewer | GPT-6.2 Sol | Muse Ember 1.1 Free | Evidence, leakage, reproducibility, protocol adherence |

DeepSeek offers low, high and max only, so medium work goes to GPT-6.2 Sol.

## Evidence rules

- Audit each source before use: date, release, license, coverage, overlap, checksum. Public access does not grant reuse rights.
- Keep raw records and a reversible mapping. Match by full InChIKey and CID. Quarantine ambiguous or discordant records.
- Store source, record ID, DOI or PMID, species, system, assay, units and classification rule per observation. Mark missing metadata.
- Separate positive, negative, unknown and conflicting evidence. Absence is not negative.
- Substrate and inhibitor are separate questions. Binding or activity alone does not show BBB transport. Efflux is not proof of entry.
- Never use predictions as experimental labels. Label proxy endpoints as such.
- Fit every data-dependent step inside training folds. Unknown labels add no loss and no metrics.

## Remaining phases

Completed phases and their full specifications are in `reports/history.md`.

- **6, additional targets:** before any training, the user approves minimum positives and negatives, scaffolds per class, fold support, evidence quality and uncertainty. Deliver validation tables or a documented deferral per target.
- **7, final evaluation and registry:** evaluate frozen candidates once under an approved protocol. Package with signature and input example. Register, resolve an alias, reproduce predictions. Check invalid inputs and abstention. Deliver `reports/inference.md`, metrics and a version manifest.
- **8, end-to-end reproduction:** clean rebuild from frozen inputs, complete report, registered inference, no-op dry run. It must not reopen selection or move aliases.

## Running

- Layout and commands: `README.md`. MLflow server: `reports/tracking.md`.
- Heavy files, snapshots and the MLflow store live in `$DATA/BBB_permeability/`.
- Snakemake 9.24.0 is in `genomic-variants`. Use `--conda-frontend conda`.
- Run `snakemake -n --use-conda --conda-frontend conda` after workflow or config changes. Every rule has a `log:`.
- The `report` rule runs alone, outside `rule all`.
