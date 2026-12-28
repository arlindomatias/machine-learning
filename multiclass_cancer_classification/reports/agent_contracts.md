# Agent assignments and delivery contracts

Recorded: 2026-12-28.
Status: initial models and exploratory extensions completed.
PCA and autoencoder comparisons completed.
Stability analyses and external validation remain pending.

## Language

All repository content must use English.
This includes documentation, comments, figures, and generated reports.
Commit messages and GitHub discussions must also use English.
Preserve original dataset identifiers and source titles.

## Ownership

The main assistant serves as project orchestrator.
At most three delegated agents may run concurrently.
The following file assignments define future implementation boundaries.
These implementation files do not exist yet.

| Owner | Responsibilities | Assigned files |
| --- | --- | --- |
| Orchestrator | Protocol, interfaces, integration, release gates | `CLAUDE.md`, `README.md`, `.gitignore`, `envs/`, shared configuration |
| Agent 1: data | Loading, validation, splitting, preprocessing | `src/data.py`, `src/preprocessing.py`, `tests/test_data.py`, `tests/test_preprocessing.py` |
| Agent 2: models | Training, validation selection, model persistence | `src/models.py`, `src/training.py`, `tests/test_models.py` |
| Agent 3: evaluation | Metrics, uncertainty, figures, independent review | `src/evaluation.py`, `src/figures.py`, `tests/test_evaluation.py`, `tests/test_integration.py` |

- The orchestrator owns this contract and shared interfaces.
- Assign additional files before agents edit them.
- Agents must not edit another owner's files.
- Report cross-boundary defects to the orchestrator.
- The orchestrator integrates changes and resolves conflicts.
- Agent 3 reviews leakage safeguards independently.
- The orchestrator releases final test evaluation.
- Execution tooling remains undecided.

## Shared data contracts

### Validated dataset

Owner: Agent 1.
Consumers: Agents 2 and 3.

- Read inputs from `$DATA/multiclass_cancer_classification/`.
- Preserve raw files and verify recorded checksums.
- Return numeric expression data with named feature columns.
- Retain sample IDs as the row index.
- Align labels explicitly using sample IDs.
- Reject duplicate, missing, or mismatched sample IDs.
- Reject unexpected dimensions, classes, and non-finite values.
- Reference dimensions: 801 samples and 20,531 features.
- Allowed labels: BRCA, COAD, KIRC, LUAD, PRAD.
- Report class counts and duplicate expression profiles.
- Resolve suspicious duplicates before freezing splits.
- Never include identifiers or labels as predictors.
- Record missing provenance without inventing historical dates.

### Split manifest

Owner: Agent 1.
Consumers: Agents 2 and 3.

- Initial proportions: 70% training, 15% validation, 15% test.
- Initial splitting seed: 42.
- Stratify both splitting steps by class.
- Document rounding and actual partition counts.
- Save explicit sample IDs for every partition.
- Every sample must belong to exactly one partition.
- Every partition must contain all five classes.
- Reuse the manifest across all model comparisons.
- Record source checksums, split parameters, and manifest checksum.
- Freeze the manifest before model selection.

### Preprocessing bundle

Owner: Agent 1.
Consumers: Agents 2 and 3.

- Fit feature selection using training samples only.
- Select 1,000 features before standardization.
- Rank by population variance in descending order.
- Break variance ties using original column order.
- Fit `StandardScaler` using selected training features only.
- Transform other partitions without refitting.
- Reject missing, additional, or reordered input columns.
- Store original columns and selected feature order.
- Persist the fitted selector and scaler.
- Use identical transformed inputs for both models.
- Check scale before proposing logarithmic transformations.
- Refit preprocessing within each cross-validation training fold.

### Class encoding

Owner: orchestrator.
Consumers: all agents.

| Integer | Label |
| --- | --- |
| 0 | BRCA |
| 1 | COAD |
| 2 | KIRC |
| 3 | LUAD |
| 4 | PRAD |

Persist this mapping alongside every fitted model.
Probability columns must follow this exact order.

### Model delivery

Owner: Agent 2.
Consumer: Agent 3.

- Training receives training and validation partitions only.
- Compare L2 logistic regression against the specified MLP.
- Follow the architecture recorded in `../CLAUDE.md`.
- Select hyperparameters using validation macro F1.
- Monitor validation loss for MLP early stopping.
- Restore the best MLP weights.
- Freeze search grids and budgets before model selection.
- Freeze training seeds and tie-breaking rules beforehand.
- Log every candidate, including failed training attempts.
- Never select seeds using test performance.
- Deliver fitted models, configurations, and validation results.
- Persist dependency versions, seeds, and training histories.
- Record preprocessing and split manifest identifiers.
- Do not refit on combined partitions without protocol revision.

### Prediction delivery

Owner: Agent 2.
Consumer: Agent 3.

- Return one prediction row per requested sample.
- Preserve sample IDs and their requested order.
- Return five finite probabilities per sample.
- Require probabilities within the interval `[0, 1]`.
- Require row sums within absolute tolerance `1e-6`.
- Derive predicted classes using probability argmax.
- Reloaded predictions must match within absolute tolerance `1e-6`.
- Use zero relative tolerance for these comparisons.
- Training must never access test samples.
- Test access occurs only after the release gate.

### Evaluation delivery

Owner: Agent 3.
Consumer: orchestrator.

- Primary metric: macro F1 across all five classes.
- Primary contrast: MLP macro F1 minus logistic macro F1.
- Report accuracy and per-class precision, recall, and F1.
- Include class counts and labeled confusion matrices.
- Use the fixed class order throughout.
- Define undefined precision or F1 values as zero.
- Document this convention in evaluation outputs.
- Estimate uncertainty using paired, stratified bootstrap resampling.
- Resample identical test IDs for both models.
- Preserve each class's sample count during resampling.
- Report 95% percentile intervals for the primary contrast.
- Freeze bootstrap seed and replicate count before evaluation.
- Separate sampling uncertainty from training-seed variability.
- These intervals condition on the frozen fitted models.
- An inconclusive difference does not establish equivalence.
- Report results only from completed executions.

## Release gates

| Gate | Required evidence | Release authority |
| --- | --- | --- |
| Data ready | Validation, provenance gaps, frozen split manifest | Orchestrator |
| Integration ready | Synthetic tests and independent leakage review | Orchestrator |
| Models frozen | Configurations, seeds, selection rules, evaluation settings | Orchestrator |
| Test released | Earlier gates passed; no unresolved blocking defects | Orchestrator |
| Results accepted | Metrics, uncertainty, persistence checks, reproducible outputs | Orchestrator |

Freeze primary model selection and seed aggregation before testing.
Do not revise model choices using test results.
Define extension protocols before accessing their test outcomes.

## Required verification

- Shuffled label rows preserve correct sample alignment.
- Missing or duplicate IDs cause clear failures.
- Splits are disjoint and cover every sample.
- Modified test values cannot alter fitted training preprocessing.
- Both models receive identical selected features.
- Predictions satisfy probability and class-order contracts.
- Reloaded pipelines reproduce original predictions.
- Synthetic tests run without downloading the dataset.
- Run `python -m pytest -q` when tests exist.

## Handoff contract

Each agent must provide these fields:

| Field | Required content |
| --- | --- |
| Scope | Assigned task and owned files |
| Changes | Files changed and implemented behavior |
| Interfaces | Inputs, outputs, and schema compliance |
| Verification | Exact commands and observed outcomes |
| Artifacts | Output paths and corresponding run identifiers |
| Blockers | Unresolved defects and missing decisions |
| Pending | Tests or experiments not executed |

Agents must distinguish implemented behavior from proposed behavior.
The orchestrator verifies evidence before accepting each handoff.

## Output placement

| Location | Contents |
| --- | --- |
| `data/` | Input metadata and split manifests |
| `artifacts/` | Models and fitted preprocessing bundles |
| `results/` | Final comparison and per-class tables |
| `plots/` | Evaluation and diagnostic figures |
| `reports/` | Protocols, configurations, versions, and written conclusions |
| `envs/` | Environment definitions and dependency locks |

Keep raw data and generated models outside Git.
Document runnable commands after selecting execution tooling.

## Initial execution sequence

1. Orchestrator freezes interfaces and remaining configuration choices.
2. Agent 1 implements validation and preprocessing.
3. Agent 2 implements models using synthetic inputs.
4. Agent 3 implements evaluation using synthetic predictions.
5. Orchestrator integrates deliveries and executes verification.
6. Agent 2 runs training and validation selection.
7. Agent 3 reviews safeguards and frozen configurations.
8. Orchestrator releases final test evaluation.
9. Agent 3 produces comparisons and uncertainty estimates.
10. Orchestrator consolidates outputs and scientific limitations.

The first milestone compares logistic regression and the MLP.
SVM and random forest follow under separate configurations.
PCA and autoencoder comparisons require separate experimental protocols.
Tumor classification does not validate clinical screening.
