# Dataset lineage tracking (Phase 2)

Metadata-only MLflow dataset tracking for `BBB_permeability`, implemented by
`scripts/mlops/track_datasets.py` with the existing `tracking` environment
(`BBB_permeability/envs/tracking.yaml`: Python 3.12.16, MLflow 3.18.1). The
script is **Snakemake-only** (no CLI) and reads named `snakemake` objects.

**First live snapshot (2026-12-18):** `bbb_dataset_lineage`, run
[`49b2f8f368884f66b18996cc42568501`](http://127.0.0.1:5000/#/experiments/3/runs/49b2f8f368884f66b18996cc42568501).
All 14 input hashes were independently checked against the server's REST response.
This records file identity, not scientific acceptance of the linkage policy.

## Safety and scope

- Logs only metadata: paths, sizes, SHA-256, MLflow dataset digests, contexts,
  Git state, environment versions, and the local receipt under `logs/`.
- **Never uploads** rows, samples, raw structures, secrets, schemas, profiles,
  or artifacts. Files are streamed only for hashing; config/manifest/tables are
  not parsed. No `log_artifact`, `log_table`, parameters, or metrics are used.
- Uses `MetaDataset` + `LocalArtifactDatasetSource` with `mlflow.log_input`.
- Accepts **loopback HTTP only**: `http://127.0.0.1:<port>`, `localhost`, or
  `[::1]`; rejects credentials, paths, queries, fragments, and other schemes or
  hosts.
- Writes progress, run ID, and verification checks to `snakemake.log[0]`.

## Snakemake interface

| Object | Name | Required | Meaning |
|---|---|---|---|
| `input` | `compounds`, `evidence`, `manifest` | yes | One existing file each. |
| `input` | `qc` | yes | One or more aggregate quality-control tables. |
| `input` | `config`, `locks`, `code` | yes | One file or list; duplicates within a kind rejected. |
| `params` | `tracking_uri` | yes | Loopback HTTP MLflow tracking URI. |
| `params` | `experiment` | yes | MLflow experiment name (created if absent). |
| `params` | `run_name`, `repo_root` | no | Default run name; Git root auto-detected otherwise. |
| `output` | `receipt` | yes | Local JSON receipt path under `logs/`. |
| `log` | index `0` | yes | Rule log file used directly by the script. |

## Inspect the snapshot

Start the [local server](tracking.md) before running the [workflow](linkage.md).
The [tracking rule](../Snakefile) uses [separate server settings](../config/tracking.yaml)
so a change of tracking destination does not invalidate acquisition inputs.
Open the run and inspect **Datasets**. Find `evidence:BBB_permeability/data/evidence.tsv` and
compare its digest with the first 32 characters of `sha256sum data/evidence.tsv`
from the project directory. Compare full hashes in `logs/dataset_tracking_receipt.json`.
The initial run tracked 14 inputs. Phase 2B adds four aggregate audit tables
and two scripts. Compare the evidence digest across runs to check that only
the diagnostics changed. An unchanged workflow reuses the receipt.

## Logged metadata and verification

Each input becomes one `MetaDataset` (`source_type=local`, local source JSON,
null schema/profile) named `<kind>:<repo-relative or absolute path>`. Input
tags are `dataset.kind`, `dataset.sha256` (full 64-hex), `dataset.size_bytes`,
and MLflow's `mlflow.data.context`:

- `compounds` → `compounds`; `evidence` → `evidence`; `qc` → `quality_control`;
  `manifest` → `manifest`; `config` → `config`; `lock` → `environment_lock`;
  `code` → `code`.

`dataset.digest` uses `sha256[:32]` because MLflow caps `Dataset.digest` at 36
characters; use `dataset.sha256` or the receipt for exact identity. Run tags
record tracking schema/purpose, `data_uploaded=false`, Git commit/branch/dirty,
`git.status_sha256`, status entry count/porcelain (when ≤6000 chars), and
Python/MLflow/SQLAlchemy/platform/Conda environment versions. The run
description notes metadata-only tracking.

The receipt (`schema_version=1`, written atomically after verification) records
experiment/run IDs, UI URL, status, `uploads="metadata_only"`, input metadata,
Git snapshot, environment, and checks. After logging, the script retrieves the
run with `MlflowClient.get_run` and verifies: `FINISHED` status; experiment ID;
exact run tags and description; all dataset names, digests, local sources, null
schema/profile, contexts, full SHA-256, sizes, and kinds; and
`client.list_artifacts(run_id) == []`. Any mismatch exits nonzero without a
receipt.

## Synthetic verification (2026-12-18)

- Actual Snakemake **9.24.0** (`--use-conda --cores 1`) ran a throwaway
  `/tmp/opencode/phase2_snakemake_final/Snakefile` (outside the repo) with the
  existing `tracking` env and 9 synthetic fixtures: compounds, evidence, QC,
  manifest, config, two locks, two code files.
- Isolated temporary MLflow server on **port 5013** (live server on 5000
  untouched), SQLite/artifacts under `/tmp/opencode`; experiment
  `synthetic-snakemake-lineage-final`, run
  `71816a316edb4605a650e00e68206921`. All readback checks passed.
- Rule log capture via `snakemake.log[0]` was confirmed in
  `logs/track_datasets.log`. After stopping/restarting the temporary server,
  independent retrieval matched all 9 actual SHA-256 hashes/digests, tags,
  contexts, empty params/metrics, zero artifacts, and no fixture content
  strings in metadata.
- Temporary server stopped, port 5013 closed, no repository `mlruns/`, and no
  live tracking backend contacted.

## Limitations

- A successful tracking run is not a validation of the scientific inputs.
- Only file existence is checked here; schema, row counts, manifest semantics,
  and permissions belong to acquisition/QC rules.
- Git status is a startup snapshot; oversized porcelain output may be omitted
  from run tags but remains in the receipt with `git.status_sha256`.
- Local MLflow lacks auth/TLS; see [tracking.md](tracking.md) for Phase 0
  operations and limitations.
