# Feature representation tracking (Phase 3)

Metadata-only MLflow lineage for **one representation per Snakemake script
invocation**, implemented by `scripts/mlops/track_features.py` with the existing
`tracking` environment (`BBB_permeability/envs/tracking.yaml`: Python 3.12.16,
MLflow 3.18.1). The script is **Snakemake-only** (no CLI) and reads the named
`snakemake` objects below. The orchestrator owns the `Snakefile` wildcard rule
and passes one representation (`FS01`, `FS04`, `FS05`, `FS07`, etc.) per run.

## Compare the first four runs

Open [bbb_feature_representations](http://127.0.0.1:5000/#/experiments/4)
on the local server. Filter by
`tags.source.dataset_run_id = '1682decc29aa4b91a43ecc95cd0e91d8'`.
Select the four runs and compare `representation`, `feature.columns` and
`feature.morgan.radius`. FS05 and FS07 both use radius 2; the difference
of 12 columns is the FS01 descriptor block. The tag `feature.index_sha256`
must match across all four runs, whereas `feature.matrix_sha256` differs.
Cross-check both against [feature QC](../results/feature_qc.tsv).
These parameters describe the inputs, not predictive performance.

## Snakemake interface

| Object | Name | Required | Meaning |
|---|---|---|---|
| `input` | `matrix` | yes | Exactly one existing numeric feature-matrix file. **Format agnostic**: never parsed, only streamed for SHA-256 and registered as metadata. |
| `input` | `index` | yes | Exactly one existing row-index file (format agnostic; hashed only). |
| `input` | `provenance` | yes | One or more existing files (list), e.g. cohort mapping, configs, code, environment locks, feature dictionary and QC tables. All are hashed and logged with context `provenance`. |
| `input` | `lineage` | yes | Existing Phase 2 `dataset_tracking_receipt.json`. Parsed only for metadata (`run_id` linked into tags) and validated as a successful metadata-only schema-1 receipt. |
| `output` | `receipt` | yes | Local JSON receipt under `logs/` (written atomically after verification). |
| `params` | `tracking_uri` | yes | Loopback HTTP MLflow tracking URI only (`http://127.0.0.1:<port>`, `localhost`, or `[::1]`; no credentials, path, query, or fragment). |
| `params` | `experiment` | yes | MLflow experiment name, tagged `purpose=feature-tracking`. The upstream run must be active and finished on the same server. |
| `params` | `representation` | yes | Representation identifier (e.g. `FS01`). Logged as parameter, tag, and default run-name component. |
| `params` | `feature_params` | yes | Non-empty mapping of actual scientific parameters for this representation, including dimensions if available (e.g. descriptor set, fingerprint radius/bits, counts). Never inferred from the matrix because the matrix is not parsed. |
| `params` | `run_name`, `repo_root` | no | Optional explicit run name; Git root auto-detected otherwise. |
| `log` | index `0` | yes | Rule log file used directly for progress and verification messages. |

Inputs may be plain file paths or lists as usual in Snakemake; duplicate paths
across inputs and a receipt path equal to any input are rejected. **Feature
parameters:** nested mappings are flattened with dots; values are stored as
strings (`null`, JSON arrays/objects). Each parameter is logged with a
`feature.` prefix plus a separate `representation` parameter, e.g.
`representation=FS01`, `feature.descriptor_set=...`,
`feature.fingerprint.radius=2`. Keys and values are checked against MLflow
limits.

## Logged metadata and verification

Each input file becomes one `MetaDataset` (`LocalArtifactDatasetSource`,
`source_type=local`, null schema/profile) named `<kind>:<repo-relative or
absolute path>`, using `mlflow.log_input` and these contexts:

| Kind | MLflow dataset context |
|---|---|
| `matrix` | `feature_matrix` |
| `index` | `row_index` |
| `provenance` | `provenance` |
| `lineage` | `dataset_lineage_receipt` |

Input tags: `dataset.kind`, full 64-hex `dataset.sha256`, `dataset.size_bytes`,
`feature.representation`, plus MLflow's `mlflow.data.context`.
`dataset.digest` is `sha256[:32]` because MLflow caps `Dataset.digest` at 36
characters; use `dataset.sha256` or the receipt for full identity.

Run tags include feature-tracking schema/purpose/script, `data_uploaded=false`,
representation, full matrix/index SHA-256 and byte sizes, provenance file count,
Phase 2 source `source.dataset_run_id` and receipt SHA-256 (plus source
experiment/tracking URI when present), Git commit/branch/dirty/status SHA-256
and porcelain when ≤6000 chars, and Python/MLflow/SQLAlchemy/platform/Conda
environment versions. The run description states metadata-only tracking. No
metrics are logged.

After logging, the script retrieves the run with `MlflowClient.get_run` and
checks: `FINISHED` status, experiment ID, run name, exact logged parameters,
expected run tags and description, no metrics, every dataset input's name,
digest, local source, null schema/profile, context, full SHA-256, byte size and
representation tag, and `list_artifacts(run_id) == []`. Any mismatch exits
nonzero before writing a receipt. The receipt records experiment/run IDs, UI
URL, representation, flattened feature parameters, all input hashes/metadata,
the linked source dataset receipt metadata, Git state, environment, and
verification checks.

## Safety and scope

- **Metadata only:** files are streamed only for SHA-256. The matrix and index
  are never parsed or validated for numeric content, shape, missingness or
  leakage; those checks belong to the representation/QC rules. No rows, feature
  values, identifiers, secrets, schemas, profiles, or artifacts are uploaded.
  The lineage receipt is parsed only for its tracking metadata.
- **Loopback HTTP only**, matching the local server setup in
  [tracking.md](tracking.md). No authentication/TLS should be assumed outside
  local development.
- A successful tracking run confirms file identity and metadata consistency,
  **not** scientific validity or acceptance of a representation.
- The script does not contact or verify the Phase 2 source run; it links the
  source `run_id` declared by the validated receipt.
- Existing helper code from `track_datasets.py` is not imported because that
  script executes its Snakemake entry point on import; this script keeps its
  own concise validation/logging helpers without modifying existing scripts.

## Synthetic verification (2026-12-18 local; UTC 2026-12-19)

- Ran actual Snakemake **9.24.0** (`--use-conda --cores 1`) on a throwaway
  `/tmp/opencode/feature_tracking_test/Snakefile` with the existing `tracking`
  environment and **9 synthetic fixtures** under `/tmp/opencode`: one
  format-agnostic matrix, one index, six provenance files (cohort mapping,
  config, code, lock, dictionary, QC) and a synthetic schema-1 lineage receipt.
  No project data or live server (`127.0.0.1:5000`) was used.
- Isolated temporary MLflow 3.18.1 server on **port 5014** with SQLite/artifacts
  under `/tmp/opencode/feature_tracking_test/mlflow`; experiment
  `synthetic-feature-lineage-test`, run
  `99161ca7cf584f3989ecb93651c5ed16` (`synthetic-feature-FS01`).
- 9/9 built-in readback checks passed: status, experiment ID, run name, 7
  parameters (including nested fingerprint parameters), 33 tags, description,
  no metrics, 9 dataset inputs, no artifacts. Independent client/REST retrieval
  after stopping and restarting the temporary server confirmed all 9 SHA-256
  hashes/contexts against fixture files and receipt, matching params/tags,
  `FINISHED`, zero artifacts, and no synthetic fixture values in metadata.
- Negative interface tests through Snakemake confirmed non-loopback URI refusal
  and malformed/invalid lineage receipt refusal. Temporary server stopped,
  port 5014 closed; no repository workflow or data changes, no `mlruns/`, and no
  commits.
