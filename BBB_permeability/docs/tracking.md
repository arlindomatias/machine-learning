# Local MLflow tracking server (Phase 0)

Hands-on record for the approved Phase 0 tracking setup in `BBB_permeability`.
This setup logs a **synthetic smoke test only** under `$DATA/BBB_permeability`;
it contains no scientific data and is not a scientific experiment.

## What this setup teaches

1. **Tracking server**: `mlflow server` serves the MLflow UI and REST API on
   loopback (`http://127.0.0.1:5000`).
2. **Backend store**: SQLite (`tracking.db`) stores experiments, runs, params,
   metrics, tags, and other metadata.
3. **Artifact store**: run artifacts are proxied through the server and written
   under `$DATA/BBB_permeability/mlflow/artifacts`.
4. **Experiment groups runs**: the smoke experiment
   `mlops-tracking-smoke` is deliberately separate from future scientific
   experiments. One run records params (`smoke_marker`,
   `artifact_format`), a metric (`smoke_score`), tags including
   `scientific_data=false`, and one JSON artifact.
5. **Persistence is in `$DATA`, not in the server process**: stopping and
   restarting the server keeps the same run ID and artifact bytes.
6. **UI vs client**: the UI shell and the REST API use the same server data.
   Verification compares the Python `MlflowClient` view with the REST endpoints
   used by the UI, including exact artifact bytes.
7. **Loopback only**: the server binds `127.0.0.1` and allows only loopback
   hosts. There is no authentication or TLS; this is local development setup,
   not a shared/public deployment.

## Persistent layout and storage check

Expected environment variable: `DATA` points to the datasets root. On this
host it is `/mnt/sda2/HD/Datasets`. Paths below are outside Git.

```text
$DATA/BBB_permeability/mlflow/
├── tracking.db                      # SQLite backend store
├── artifacts/                       # proxied artifact destination
│   └── 1/<run_id>/artifacts/smoke/smoke_artifact.json
├── smoke/                           # smoke manifest and verification records
│   ├── smoke_<run_id>.json
│   └── smoke_verify_<run_id>.json
├── tracking_server.log              # appended server log
└── tracking_server.pid              # server process-group/session leader PID
```

Verify storage before starting (run this first if setting up again):

```bash
: "${DATA:?Set DATA to the datasets root, e.g. export DATA=/mnt/sda2/HD/Datasets}"
df -h "$DATA"
test -d "$DATA" && test -w "$DATA"
mkdir -p "$DATA/BBB_permeability/mlflow/artifacts" \
         "$DATA/BBB_permeability/mlflow/smoke"
touch "$DATA/BBB_permeability/mlflow/.write_test"
rm "$DATA/BBB_permeability/mlflow/.write_test"
```

On 2026-12-18 the shared disk was mounted and writable with about 359 GB
available (`df -h /mnt/sda2/HD/Datasets` showed 932G total, 574G used, 359G
available, 62% use). The `BBB_permeability` directory was created after the
existence/write check because it did not exist yet.

## Pinned isolated Conda environment

Files:

- Environment YAML: `BBB_permeability/envs/tracking.yaml` (`name: tracking`)
- Exact Linux lock: `BBB_permeability/envs/tracking.linux-64.pin.txt`

Direct pins in the YAML are `python=3.12.16` and `mlflow=3.18.1` from
`conda-forge`. The installed environment reports Python 3.12.16, MLflow
3.18.1, SQLAlchemy 2.1.10, and SQLite 3.55.0.

Create the environment (already done on this host):

```bash
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
export CURL_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
conda env create -f BBB_permeability/envs/tracking.yaml
```

Exact replay on a fresh host (do not run over an existing environment):

```bash
# after removing/renaming an existing tracking env if needed
conda create -n tracking --file BBB_permeability/envs/tracking.linux-64.pin.txt
```

The SSL variables are only needed for Conda network operations on this host:
its base Anaconda certificate bundle
(`/home/arlindo/anaconda3/ssl/cacert.pem`) is empty. The base installation and
global Conda configuration were not modified. MLflow itself talks over
loopback HTTP for this setup.

Verify the environment matches its lock and check versions:

```bash
conda list -n tracking --explicit | \
  diff -u BBB_permeability/envs/tracking.linux-64.pin.txt -
"$(conda info --base)/envs/tracking/bin/python" -c \
  "import mlflow, sqlalchemy, sqlite3, sys; \
   print(sys.version.split()[0], mlflow.__version__, sqlalchemy.__version__, sqlite3.sqlite_version)"
```

Expected: no diff from the lock, and
`3.12.16 3.18.1 2.1.10 3.55.0`.

## Shell variables and server management

Set these in every new shell (from the repository root, or use absolute paths):

```bash
: "${DATA:?Set DATA to the datasets root, e.g. export DATA=/mnt/sda2/HD/Datasets}"
export REPO="$HOME/github/machine-learning"
export TRACKING_BIN="$(conda info --base)/envs/tracking/bin"
export MLFLOW_HOME="$DATA/BBB_permeability/mlflow"
export MLFLOW_TRACKING_URI="http://127.0.0.1:5000"
export MLFLOW_DISABLE_TELEMETRY=true
export PYTHONUNBUFFERED=1
cd "$REPO"
mkdir -p "$MLFLOW_HOME/artifacts" "$MLFLOW_HOME/smoke"
```

### Start

`setsid` detaches the server in a new session/process group. The PID file
contains that group leader; MLflow 3.18.1 also starts a uvicorn child, a job
runner, and huey consumer children in the same group.

```bash
setsid bash -c '
  echo $$ > "$1"
  exec "$2" server \
    --host 127.0.0.1 \
    --port 5000 \
    --workers 1 \
    --backend-store-uri "sqlite:///$3/tracking.db" \
    --default-artifact-root "mlflow-artifacts:/" \
    --artifacts-destination "$3/artifacts" \
    --allowed-hosts "127.0.0.1,127.0.0.1:*,localhost,localhost:*"
' _ "$MLFLOW_HOME/tracking_server.pid" "$TRACKING_BIN/mlflow" "$MLFLOW_HOME" \
  >> "$MLFLOW_HOME/tracking_server.log" 2>&1 < /dev/null &

for _ in $(seq 1 120); do
  curl -fsS --max-time 2 "$MLFLOW_TRACKING_URI/health" >/dev/null 2>&1 && break
  sleep 0.5
done
sleep 0.2
cat "$MLFLOW_HOME/tracking_server.pid"
curl -fsS "$MLFLOW_TRACKING_URI/health"; echo
```

Notes:

- The backend URI has four slashes after `sqlite:` when `$MLFLOW_HOME` is an
  absolute path (`sqlite:////mnt/...`), as required for an absolute SQLite
  path in SQLAlchemy.
- `--serve-artifacts` is the default in MLflow 3.18.1;
  `--default-artifact-root "mlflow-artifacts:/"` records proxied artifact
  URIs, and `--artifacts-destination "$MLFLOW_HOME/artifacts"` keeps the files
  under `$DATA`.
- `--allowed-hosts` needs the port wildcards (`127.0.0.1:*`, `localhost:*`):
  the host header includes `:5000`. A list without ports returned HTTP 403 for
  the UI on this version.
- `--workers 1` keeps local SQLite concurrency simple.
- First startup initializes the SQLite schema and took about 44 seconds here;
  a restart took about 7 seconds. The wait loop allows 60 seconds.
- The log is appended so restart evidence is preserved.

### Status

```bash
PID=$(cat "$MLFLOW_HOME/tracking_server.pid")
ps -o pid,ppid,pgid,sid,lstart,stat,cmd -p "$PID"
pgrep -af '[u]vicorn.*mlflow|[m]lflow.server.jobs|[h]uey_consumer' || true
ss -ltnp | grep ':5000'          # must show 127.0.0.1:5000, not 0.0.0.0/[::]
curl -fsS "$MLFLOW_TRACKING_URI/health"; echo
curl -fsS "$MLFLOW_TRACKING_URI/version"; echo
ls -l "$MLFLOW_HOME/tracking.db"
```

`/health` returns `OK` with HTTP 200, `/version` returns `3.18.1`, and the UI
root `/` returns HTTP 200 HTML (`<title>MLflow</title>`).

### Stop

Kill the whole process group (negative PID), not only the parent launcher, so
uvicorn and job workers stop too:

```bash
PID=$(cat "$MLFLOW_HOME/tracking_server.pid")
kill -TERM -- "-$PID"
for _ in $(seq 1 60); do
  kill -0 -- "-$PID" 2>/dev/null || break
  sleep 0.5
done
kill -0 -- "-$PID" 2>/dev/null && kill -KILL -- "-$PID" || true
ss -ltnp | grep ':5000' || echo "port 5000 closed"
```

Do **not** delete `tracking.db` or `artifacts/` when stopping or restarting.

### Restart and verify the same run

Stop using the stop block above, confirm port 5000 is closed, start again
using the start block, wait for `/health`, then verify the previously recorded
run ID:

```bash
"$TRACKING_BIN/python" scripts/mlops/tracking_smoke.py verify --run-id "$RUN_ID"
```

The verification reads only the persistent server/database/artifacts and
recomputes the artifact SHA-256; it does not recreate the run.

## Smoke script and verification

The reusable script is `scripts/mlops/tracking_smoke.py`. It refuses a
non-loopback tracking URI. By default it uses
`$MLFLOW_TRACKING_URI` (or `http://127.0.0.1:5000`) and stores manifests under
`$DATA/BBB_permeability/mlflow/smoke/`; `--state-dir` overrides that.

### Log a smoke run

```bash
RUN_ID=$("$TRACKING_BIN/python" scripts/mlops/tracking_smoke.py log | \
  "$TRACKING_BIN/python" -c 'import json, sys; print(json.load(sys.stdin)["run_id"])')
echo "$RUN_ID"
"$TRACKING_BIN/python" scripts/mlops/tracking_smoke.py verify --run-id "$RUN_ID"
```

`log` creates/reuses the active experiment `mlops-tracking-smoke`, creates a
new run, synchronously logs params, one metric, tags, and
`smoke/smoke_artifact.json`, terminates the run as `FINISHED`, and writes
`smoke/smoke_<run_id>.json` as the expected-content manifest.

The smoke artifact contains only a marker, a counter (`value: 42`), the run
ID, and `scientific_data: false`; it is not scientific data.

### What `verify` checks (16 checks)

`verify` prints one JSON document, exits nonzero if any check fails, and writes
the same summary to `smoke/smoke_verify_<run_id>.json`:

- **Client**: run status/experiment/run name/artifact URI; params; metrics;
  tags; experiment metadata; artifact directory listing and file size; client
  artifact download SHA-256, byte length, and parsed JSON content.
- **REST/UI API vs client**: `/health`; `/version`; UI `/` HTML shell;
  experiments/get agrees with client; runs/get fields, params, metrics, and
  tags agree with client; runs/search finds the same run and metric;
  artifacts/list agrees with client; streaming artifact download
  (`/api/2.0/mlflow-artifacts/artifacts/...`) matches expected SHA-256, size,
  JSON content, and exact bytes from the client download; legacy UI
  `/get-artifact?...` returns the same artifact.

Inspect raw API responses without the script if desired:

```bash
curl -fsS "$MLFLOW_TRACKING_URI/health"; echo
curl -fsS "$MLFLOW_TRACKING_URI/api/2.0/mlflow/runs/get?run_id=$RUN_ID" | \
  python3 -m json.tool | head -60
curl -fsS "$MLFLOW_TRACKING_URI/api/2.0/mlflow/artifacts/list?run_id=$RUN_ID&path=smoke" | \
  python3 -m json.tool
```

Open `http://127.0.0.1:5000/#/experiments/1/runs/<run_id>` in a browser for
the rendered MLflow UI. The UI uses the same REST endpoints verified above.

## Phase 0 verification record (2026-12-18)

- **Environment**: `tracking` Conda environment; Python 3.12.16, MLflow
  3.18.1, SQLAlchemy 2.1.10, SQLite 3.55.0. Lock matches `conda list -n
  tracking --explicit` exactly.
- **Storage**: `$DATA=/mnt/sda2/HD/Datasets`, mounted and writable; persistent
  files under `$DATA/BBB_permeability/mlflow/`.
- **Experiment**: `mlops-tracking-smoke`, experiment ID `1` (only one smoke
  run; the other experiment is MLflow's `Default`).
- **Run**: `d11bc72af3f84a258144221aaf28b2a6`
  (`smoke-20261218T185118Z-3d6e9f38`), status `FINISHED`, logged at
  `2026-12-18T18:51:18Z`.
- **URLs**:
  - Server: `http://127.0.0.1:5000`
  - Run UI: `http://127.0.0.1:5000/#/experiments/1/runs/d11bc72af3f84a258144221aaf28b2a6`
- **Logged metadata**: params `smoke_marker=phase-0-tracking-smoke`,
  `artifact_format=json`; metric `smoke_score=1.0`; tags `purpose=smoke-test`,
  `scientific_data=false`, `phase=0`,
  `script=scripts/mlops/tracking_smoke.py`, plus the MLflow note tag.
- **Artifact**: `smoke/smoke_artifact.json`, 250 bytes, SHA-256
  `d6cc52d8441b4f260b15f35792edde586554e341b277c05e40d0507624e9e83c`,
  stored at
  `$DATA/BBB_permeability/mlflow/artifacts/1/d11bc72af3f84a258144221aaf28b2a6/artifacts/smoke/smoke_artifact.json`.
- **Pre-restart verification**: `18:51:29Z`, 16/16 checks passed.
- **Restart proof**: stopped process group PID `304480`; port 5000 closed and
  no MLflow/uvicorn processes remained; restarted as PID `305007`. Same run
  verified at `18:51:43Z`: 16/16 checks passed, run ID unchanged, artifact
  SHA-256/size/content unchanged, REST bytes equal client bytes. Verification
  record:
  `$DATA/BBB_permeability/mlflow/smoke/smoke_verify_d11bc72af3f84a258144221aaf28b2a6.json`.
- **Server left running at handoff**: PID file `305007` (session/PGID
  `305007`, job runner child `305032` and its huey consumers); TCP listener is
  `127.0.0.1:5000` owned by uvicorn PID `305031`; `/health` HTTP 200 `OK`,
  `/version` HTTP 200 `3.18.1`, `/` HTTP 200 HTML (701 bytes). The SQLite
  database has 2 experiments, 1 run, 2 params, 1 metric, 6 tags, 0 datasets.

## Limitations and operational notes

- Local loopback development only: no MLflow authentication, no TLS, no
  multi-user isolation, and not exposed beyond `127.0.0.1`.
- SQLite is a single local database file; use one server worker and stop the
  server before copying/backing up `tracking.db` and `artifacts/`. No automatic
  backup or retention is configured.
- The server is not registered as a system service; after a reboot or process
  death, restart it with the commands above. The persistent data remains under
  `$DATA/BBB_permeability/mlflow/`.
- MLflow 3.18.1 launches job-runner/huey child processes even when only basic
  tracking is used; stop the whole process group and allow a few seconds for
  clean shutdown.
- UI verification covers the HTTP HTML shell and the REST endpoints against
  the Python client; no browser/JavaScript click-through was performed.
- The host's empty base Anaconda certificate bundle required the SSL
  environment overrides for Conda network commands; no global cert/config
  changes were made.
- Only Phase 0 was performed. No scientific data, source acquisition, model
  training, registry entries, datasets, or scientific conclusions exist yet.
  The `Default` and `mlops-tracking-smoke` experiments contain synthetic
  tracking metadata only.
