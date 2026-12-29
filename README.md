# Machine learning

Snakemake + R workflows applying machine learning to public cancer genomics data.

| Project | Dataset | Role |
|---|---|---|
| [`brca_tumor_normal_classification/`](brca_tumor_normal_classification) | TCGA-BRCA | Tumor vs. normal classification from RNA-seq (12 models: kNN, random forest, LASSO/elastic net, SVM, nearest shrunken centroids, xgboost, DLDA), clustering, Reactome enrichment, copy number ([report](https://arlindomatias.github.io/machine-learning/brca_tumor_normal_classification/reports/report.html)) |
| [`BBB_permeability/`](BBB_permeability) | B3DB | BBB+ versus BBB− benchmark from structure; frozen SVM/FS05, Phase 6 evidence reviews ([report](https://arlindomatias.github.io/machine-learning/BBB_permeability/reports/report.html)) |
| [`multiclass_cancer_classification/`](multiclass_cancer_classification) | UCI RNA-Seq 401 | Five tumour types from expression (MLP against logistic regression, SVM, forest, PCA, autoencoder), macro F1 as primary metric ([report](multiclass_cancer_classification/reports/report.html)) |

## Layout

Projects follow the same layout as the `bulk-rna-seq` repository:

| Folder | Contents |
|---|---|
| `<project>/data/` | Inputs and intermediate objects (`*.rds` and fitted models are not versioned) |
| `<project>/results/` | Final results, **tables only** (`.tsv`/`.csv`) |
| `<project>/plots/` | All figures |
| `<project>/reports/` | Self-contained `report.html` (built in Python), session information, and the protocol, decision and review documents of the project |
| `<project>/envs/` | Conda environments (`envs/<name>.yaml` with `name: <name>`, plus `<name>.linux-64.pin.txt`) |
| `scripts/envs/` | Environments shared by every project. `report.yaml` renders every `reports/report.html` |
| `<project>/logs/`, `cache/` | Rule logs and downloaded annotation (not versioned) |
| `scripts/` | Shared scripts: `html_report.py` (copied from `bulk-rna-seq/scripts/`, keep identical) and one folder per pipeline. `scripts/classification/` holds the shared workflow (`workflow.smk`), its scripts and its conda environments (`envs/<name>.yaml` with `name: <name>`, plus `<name>.linux-64.pin.txt`). See its README. `scripts/expression_classification/` holds the Python modules and entry points of `multiclass_cancer_classification`. |

- **Heavy raw files never go into the repository:** they live under `$DATA/<dataset>/`, with
  `DATA` set to your datasets folder. Snakefiles read the path from the environment.
- Dataset-specific values (inputs, classes, models, cutoffs, seed) go in each project's `config.yaml` and `config/`.
  `brca_tumor_normal_classification` keeps a short `Snakefile` that includes the shared workflow.
  `BBB_permeability` and `multiclass_cancer_classification` each keep one complete `Snakefile`,
  as the standard asks.
- Every rule has a `log:`.
- Reports are versioned and published with GitHub Pages (branch `main`, root, `.nojekyll`):
  `https://arlindomatias.github.io/machine-learning/<project>/reports/report.html`.
- Plot code is wrapped in `# <figure name="...">` / `# </figure>` markers, so the report can show it.

## Running

```bash
export DATA=/path/to/datasets          # holds the raw inputs; read while the Snakefile is parsed
conda activate genomic-variants        # Snakemake 9.24.0, see below
cd <project>
snakemake -n --use-conda --conda-frontend conda    # dry-run
snakemake --use-conda --conda-frontend conda --cores 2
```

`DATA` is not optional for `brca_tumor_normal_classification`: its workflow reads the variable at parse time, so
even a dry-run stops with `KeyError: 'DATA'` without it.

`genomic-variants` is not defined in this repository; it is only the environment that happens to hold the
Snakemake used here. Any environment with Snakemake 9.24.0 works:

```bash
conda create -n snakemake-9 -c conda-forge -c bioconda snakemake=9.24.0
```

`mamba` is not on PATH on this machine, which is why every call passes `--conda-frontend conda`.
