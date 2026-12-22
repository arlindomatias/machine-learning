# machine-learning

Local notes, tracked in git by decision of 2026-12-21. Projects, data and how to run: see `README.md`.

Structure: pipeline (both projects)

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

### Known, out of scope

- `brca_tumor_normal_classification` schedules its own `report` rule with the reason "Code has changed since last execution". This predates 2026-12-22 and comes from commit `6bd74f9`, which edited `scripts/html_report.py` and `scripts/classification/report.py` and committed a rebuilt `report.html` without updating the Snakemake record. Its inputs are all brca files; nothing from the 2026-12-22 work touches it.
- `brca_tumor_normal_classification/reports/report.html` is 8 MB, above the 5 MB guideline.
- Four brca run records carry an environment hash that `smk_relocate.py` does not recognize.

## Conda environments

Snakemake 9.24.0 lives in `genomic-variants`. `mamba` is not on PATH, so every `--use-conda` call needs `--conda-frontend conda`.
