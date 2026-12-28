# Multiclass tumor classification

Compare TensorFlow models against regularized logistic regression.
Classify five tumor types using RNA-seq expression.
Use macro F1 as the primary metric.

Report: [`reports/report.html`](reports/report.html).

## Dataset

Source: [UCI Gene Expression Cancer RNA-Seq](https://archive.ics.uci.edu/dataset/401/gene+expression+cancer+rna+seq).

Expected dimensions: 801 samples and 20,531 features.
Classes: BRCA, COAD, KIRC, LUAD, and PRAD.

Raw inputs live under `$DATA/multiclass_cancer_classification/`:

- `data.csv`: expression matrix.
- `labels.csv`: sample labels.

Set `DATA` to your external dataset directory.
Resolve input paths through this environment variable.
File checksums are recorded in `data/raw_checksums.sha256`.
Verify them from the external dataset directory.
Download date and original archive checksum remain undocumented.
Sample identifiers must align before model training.

## Layout

| Path | Contents |
| --- | --- |
| `Snakefile` | Every step as a rule, from split to report |
| `config.yaml` | Dataset paths, splits, candidate grids, frozen digests |
| `config/report.yaml` | Files the report reads |
| `data/` | Checksums and the frozen split manifest |
| `artifacts/` | Models and fitted preprocessing objects, not versioned |
| `results/` | Final tables (`.tsv`) |
| `plots/` | Figures |
| `reports/` | `report.html`, selection and test records, protocol documents |
| `envs/` | Conda environments and their locks |
| `tests/` | Fast tests on synthetic data |
| `logs/` | One log per rule, not versioned |

Reusable modules live in the repository-level
[`scripts/expression_classification/`](../scripts/expression_classification).
They contain nothing specific to this dataset.

## Running

```bash
conda activate genomic-variants        # Snakemake 9
cd multiclass_cancer_classification
export DATA=/path/to/datasets
snakemake -n --use-conda               # dry-run
snakemake --use-conda --cores 2
```

The `split` and `preprocess` rules compare their output against the SHA-256 values in
`config.yaml` and stop the run when either changes.

`conda list --explicit` cannot record pip packages, so
`envs/multiclass-cancer.linux-64.pin.txt` pins the conda half of the analysis environment and
`envs/multiclass-cancer.post-deploy.sh` adds TensorFlow 2.22.1 and Keras 3.16.0.
Snakemake runs that script when it creates the environment.
The environment uses Python 3.13.9 and scikit-learn 1.7.2.
`envs/multiclass-report.yaml` holds the report environment; its lock comes from a fresh
installation on 2026-12-28, not from the environment that produced the results.

Tests run from this directory and need no dataset:

```sh
python -m pytest -q
```

## Protocol and findings

Every protocol was frozen before the corresponding training.

| Document | Contents |
| --- | --- |
| [`reports/data_validation.md`](reports/data_validation.md) | Counts, identifier checks, provenance |
| [`reports/preprocessing.md`](reports/preprocessing.md) | Fitted selection and scaling bundle |
| [`reports/initial_comparison_protocol.md`](reports/initial_comparison_protocol.md) | Confirmatory candidates, selection, test release |
| [`reports/initial_comparison.md`](reports/initial_comparison.md) | MLP against logistic regression |
| [`reports/svm_forest_protocol.md`](reports/svm_forest_protocol.md) | SVM and forest extensions |
| [`reports/extension_comparison.md`](reports/extension_comparison.md) | Exploratory extension results |
| [`reports/reduction_protocol.md`](reports/reduction_protocol.md) | PCA and autoencoder comparison |
| [`reports/reduction_comparison.md`](reports/reduction_comparison.md) | Exploratory reduction results |
| [`reports/agent_contracts.md`](reports/agent_contracts.md) | Delegation responsibilities and interfaces |

Selection used validation macro F1 only. The test partition was opened once, after both
confirmatory models were frozen. Everything after the initial comparison is exploratory.

## Status

The pipeline runs end to end and reproduces the released numbers for five of the six models.
The autoencoder is not deterministic: retraining on 2026-12-28 selected epoch 34 instead of 36
and moved its test macro F1 from 0.9728 to 0.9861, a single sample.
Stability analyses (learning curves, alternative partitions) and external validation remain
pending. See `CLAUDE.md` for the experimental protocol.
