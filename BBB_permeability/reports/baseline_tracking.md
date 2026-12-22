# Baseline and fold tracking (Phase 4)

Importable Python helper for metadata-only MLflow tracking of a baseline
comparison and its nested folds. It is implemented by
`scripts/mlops/baseline_tracking.py` and uses the existing `tracking`
environment (`BBB_permeability/envs/tracking.yaml`: Python 3.12.16, MLflow
3.18.1, SQLAlchemy 2.1.10, scikit-learn 1.10.0). This is deliberately a helper
module, not a Snakemake workflow, script CLI or scientific runner; the later
ML scientist owns feature/label generation, fitting and calling this API. No
workflow or existing script was modified.

## Python interface

```python
from scripts.mlops.baseline_tracking import baseline_run, fold_run, log_results

with baseline_run(
    tracking_uri, experiment, name, params, inputs, feature_receipt
) as parent_id:
    with fold_run(fold) as child_id:
        log_results(metrics, artifacts=(plot_path, table_path))
    log_results(parent_metrics, artifacts=[parent_plot, parent_table])
```

`from scripts.mlops.baseline_tracking import ...` works with the repository
root on `sys.path` (namespace package); alternatively put `scripts/mlops` on
`PYTHONPATH` and import `baseline_tracking`.

| Argument | Contract |
|---|---|
| `tracking_uri` | Loopback HTTP MLflow URI only: `http://127.0.0.1:<port>`, `http://localhost:<port>` or `http://[::1]:<port>` equivalent. No credentials, path, query, fragment, HTTPS or non-loopback hosts. The feature receipt's tracking URI must match it. |
| `experiment` | Non-empty MLflow experiment name. Created with tags `purpose=baseline-tracking` and `scientific_data=false` if absent; an existing experiment must be active. |
| `name` | Non-empty parent run name, at most 250 characters. |
| `params` | Flat `dict` of scalar baseline parameters (strings, booleans, numbers, `None`). Nested mappings, lists, tuples and sets are rejected. Values are stored as MLflow strings (`None` -> `null`, booleans -> `true`/`false`); keys and values are checked against MLflow limits. |
| `inputs` | Non-empty `dict` mapping role (`[A-Za-z0-9_.-]+`, at most 100 characters) to exactly one existing file path. Duplicate resolved paths are rejected. Files are streamed only for SHA-256 and byte count; content is never parsed. |
| `feature_receipt` | Path to a successful Phase 3 feature-tracking JSON (for example `logs/features/FS01.json`). Metadata-only validation reads the JSON and checks: `schema_version == 1`, `ok == true`, `uploads == "metadata_only"`, `status == "FINISHED"`, `verification.ok == true` with every `verification.checks` value true, non-empty `run_id`/`experiment_id`/`experiment`/`representation`, and matching loopback `tracking_uri`. It must not also appear in `inputs`. |

`baseline_run` yields the parent MLflow `run_id`. Before creating any run it
retrieves the declared feature run through `MlflowClient` and requires that the
run and its experiment are active, the run is `FINISHED`, experiment ID/name
match the receipt, and run tags record schema 1, `purpose=feature-lineage`,
`data_uploaded=false` and the receipt's `feature.representation`.

`fold_run(fold)` is only valid inside an active `baseline_run`, cannot be
nested in another `fold_run`, and accepts a non-empty printable scalar fold
label (at most 200 characters, e.g. `1` or `"fold_a"`). It opens a nested MLflow
child run named `fold-<fold>`, links it to the parent with
`mlflow.parentRunId`, logs the single parameter `fold`, and yields the child
`run_id`. Fold runs do not log dataset inputs; fold metrics and plots/tables
are logged with `log_results`.

`log_results(metrics, artifacts=())` logs only to the current baseline or fold
run and requires at least one metric or artifact:

- `metrics`: flat mapping of metric names to finite scalar numbers. Booleans,
  strings, nested values, `NaN` and infinities are rejected.
- `artifacts`: optional iterable of existing local aggregate files (a bare
  single path is rejected). Allowed destinations are fixed:
  `.png`, `.pdf`, `.svg` -> `plots/<name>`; `.csv`, `.tsv`, `.csv.gz`,
  `.tsv.gz` -> `tables/<name>`. Duplicate destinations in the same run and
  artifacts equal to any registered input or the feature receipt are rejected.

On normal context exit, the helper retrieves the run and verifies status
`FINISHED`, active lifecycle, experiment ID, run name, exact params, exact
metrics, expected run tags/description, every metadata-only dataset input,
the parent link for folds, and that the logged artifact file set matches
exactly the explicit `log_results` calls. A mismatch raises `RuntimeError`
(validation/input errors raise `ValueError`, `TypeError` or
`FileNotFoundError`).

## Recorded metadata

Each baseline input and the feature receipt are registered with
`mlflow.log_input` as one `MetaDataset` per file using
`LocalArtifactDatasetSource` (`source_type=local`, null schema/profile,
`digest=sha256[:32]` because MLflow caps `Dataset.digest` at 36 characters).
Full 64-hex SHA-256 is stored in internal tags:

| Object | Name | Context | Tags |
|---|---|---|---|
| Baseline input | `input:<role>:<repo-relative or absolute path>` | `<role>` | `dataset.kind=baseline_input`, `dataset.role=<role>`, `dataset.sha256`, `dataset.size_bytes` |
| Feature receipt | `feature_receipt:<path>` | `feature_tracking_receipt` | Same tags with `dataset.kind=feature_receipt` and extra `source.feature_run_id` |

MLflow also stores `mlflow.data.context`. No rows, labels, identifiers,
matrix values, schemas or profiles are uploaded.

Common parent and child run tags include:

- `baseline_tracking.schema_version=1`, `purpose=baseline-experiment`,
  `role=baseline|fold`, `data_uploaded=false`, script path, UTC creation time,
  and `sklearn_autolog=disabled_incompatible`.
- Source feature lineage: `source.feature_run_id`,
  `source.feature_experiment_id`, `source.feature_experiment`,
  `source.feature_representation`, `source.feature_tracking_uri` and
  `source.feature_receipt_sha256`.
- Git state read from the repository containing the working directory or the
  helper path: full commit, branch (or `(detached)`), `dirty` true/false,
  `status_sha256` and entry count; `git.status_porcelain` is included only
  when its JSON text is at most 6,000 characters.
- Environment versions: Python version/implementation, platform, MLflow,
  SQLAlchemy and Conda environment name.
- Parent-only dataset tags: `dataset.input_count`, `dataset.input_roles`,
  `dataset.feature_receipt_sha256` and `dataset.<role>.sha256` per input.
- Fold-only tags: `baseline_tracking.parent_run_id` and
  `baseline_tracking.fold` (in addition to MLflow's `mlflow.parentRunId`).

## `mlflow.sklearn.autolog` compatibility

Autologging is **disabled** by this helper on baseline entry and fold entry
via `mlflow.sklearn.autolog(disable=True, silent=True)`. On the existing
environment it is not compatible with params-only, no-post-training-metrics
tracking. A probe with
`mlflow.sklearn.autolog(log_models=False, log_datasets=False,
log_post_training_metrics=False)` on a synthetic `LogisticRegression.fit`
still logged:

- 13 estimator parameters;
- 7 training metrics (`training_score`, `training_accuracy_score`,
  `training_f1_score`, `training_precision_score`, `training_recall_score`,
  `training_log_loss`, `training_roc_auc`);
- 4 artifacts (`estimator.html`, `training_confusion_matrix.png`,
  `training_precision_recall_curve.png`, `training_roc_curve.png`).

MLflow 3.18.1 always calls its estimator content logger in `fit`, so
`log_models=False`, `log_datasets=False` and
`log_post_training_metrics=False` cannot suppress those training metrics or
artifacts. The helper therefore disables sklearn autolog and records the
status as `disabled_incompatible`. The caller must not re-enable autolog
inside a tracked run. Readback also rejects any unexpected extra metric or
artifact at context exit, and explicit artifact extensions prevent model files
and raw inputs from being passed through `log_results`.

## Safety and limitations

- **Metadata-only:** input files are opened only to stream bytes for SHA-256
  and size. Matrices, labels, split members and holdout data are never parsed,
  printed, uploaded or included in artifacts; no holdout or scientific data is
  read by the helper. Only the feature receipt's JSON metadata is parsed.
- No model, pickle, dataset artifact or raw table can be logged through
  `log_results`; artifacts are restricted to explicit aggregate plot/table
  files. Direct arbitrary MLflow calls made by the caller cannot be fully
  sandboxed, which is why readback verifies the exact metric/artifact set at
  context exit.
- The upstream feature run is checked once when the baseline context opens on
  the same loopback server and URI as the receipt. The helper does not wait for
  or monitor upstream changes during the run.
- The helper does not create a baseline receipt file; it returns MLflow run
  IDs only. It does not write to the project data directories or modify the
  `Snakefile`; the ML scientist will wire the interface into the later
  workflow.
- Loopback HTTP is for local development only; no authentication or TLS is
  assumed.

## Synthetic verification (2026-12-18 local; UTC 2026-12-19)

- Isolated temporary MLflow 3.18.1 server on loopback port `5015` with SQLite
  and artifact storage under `/tmp`; the live server on port `5000` and all
  project data were untouched. No environment was installed and no commit was
  made.
- Synthetic fixtures only: binary feature blob, labels table, groups table,
  fake aggregate plot/table files, and a temporary Phase 2/Phase 3 chain. The
  upstream feature receipt (`logs/features/FS01.json`) was produced by the
  existing `scripts/mlops/track_features.py` under Snakemake 9.24.0 on
  synthetic fixtures, with 9 metadata-only inputs. No holdout or project
  scientific data was read.
- Happy path: parent baseline run
  `e4d611276d644fd99bf4acbc13f52a4e` (10 params, 4 dataset inputs including the
  feature receipt, 36 tags, 2 explicit metrics, 3 aggregate artifacts) under
  experiment `synthetic-baseline-tracking`, with nested folds
  `8392d71d3318474d9bfe261967ac776a` (`fold-1`) and
  `ab6793f5c0874df79baa06fd75f80eb3` (`fold-2`). Folds had exact `fold` params,
  explicit metrics/artifacts, parent links, zero dataset inputs and no model or
  `estimator.html` artifacts. The source feature run was
  `73addc69db5f466a8148d5a68fd8cf1b` in experiment
  `synthetic-phase4-feature-lineage` (representation `FS01`).
- The helper's readback checks passed for parent and both folds. After stopping
  and restarting the temporary server, independent `MlflowClient` and REST
  retrieval confirmed all statuses, params, tags, metrics, 4 input metadata
  entries with SHA-256/size/context matching local fixture bytes and the
  receipt, exact artifact lists, active upstream feature run, and no synthetic
  fixture content strings in metadata. Aggregate files on disk: 8 (parent 3,
  fold-1 2, fold-2 3).
- 33 negative interface tests passed: non-loopback/HTTPS/path URIs, nested
  baseline/fold contexts, nested params, duplicate/missing/list inputs, failed
  receipt verification, receipt URI mismatch, wrong-purpose upstream, deleted
  upstream, `log_results`/`fold_run` outside context, bool/NaN metrics,
  disallowed artifact suffix, artifact equal to input, bare artifact path,
  duplicate artifact destination, empty results, and an unexpected direct
  metric detected by exit readback.
- An autolog compatibility probe reproduced the incompatible training metrics
  and artifacts listed above; after the helper disabled sklearn autolog, a
  synthetic `LogisticRegression.fit` inside each fold added none of them.
- The temporary server was stopped and port `5015` closed. Only
  `scripts/mlops/baseline_tracking.py` and this document belong to this task;
  unrelated repository work was not modified.
