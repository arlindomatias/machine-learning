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
- `envs/report.yaml` renamed to `envs/bbb-report.yaml` with its lock, because the file declares `name: bbb-report`. It stays separate from `scripts/classification/envs/report.yaml`, which has `name: report` and different packages.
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
  deterministic here. Its test macro F1 moved from 0.9728 to 0.9861, one sample.
- The preprocessing bundle digest changed because joblib stores the class module path. Its
  content was verified bit-identical.
- The pin file of `multiclass-cancer` cannot record its pip packages, so
  `envs/multiclass-cancer.post-deploy.sh` installs TensorFlow and Keras after Snakemake
  creates the environment from the pin. Without it the environment had no TensorFlow.
- A new `multiclass-report` environment renders `reports/report.html` (1.6 MB).

### Known, out of scope

- `brca_tumor_normal_classification` schedules its own `report` rule with the reason "Code has changed since last execution". This predates 2026-12-22 and comes from commit `6bd74f9`, which edited `scripts/html_report.py` and `scripts/classification/report.py` and committed a rebuilt `report.html` without updating the Snakemake record. Its inputs are all brca files; nothing from the 2026-12-22 work touches it.
- `brca_tumor_normal_classification/reports/report.html` is 8 MB, above the 5 MB guideline.
- Four brca run records carry an environment hash that `smk_relocate.py` does not recognize.

## Conda environments

Snakemake 9.24.0 lives in `genomic-variants`. `mamba` is not on PATH, so every `--use-conda` call needs `--conda-frontend conda`.
