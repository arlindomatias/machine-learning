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
They are shared, not generic: the five class names are fixed in `CLASS_ORDER` and in
`report.py`, and `config.yaml` must declare the same ones. Another dataset would need those
edited.

## Running

```bash
conda activate genomic-variants        # Snakemake 9.24.0; any environment with it works,
                                       # e.g. conda create -n snakemake-9 -c conda-forge \
                                       #        -c bioconda snakemake=9.24.0
cd multiclass_cancer_classification
export DATA=/path/to/datasets
snakemake -n --use-conda --conda-frontend conda    # dry-run
snakemake --use-conda --conda-frontend conda --cores 2
```

`genomic-variants` is not defined in this repository; it is only the environment that holds the
Snakemake used here. `--conda-frontend conda` is needed because `mamba` is not on PATH on this
machine.

The `split` and `preprocess` rules compare their output against the SHA-256 values in
`config.yaml` and stop the run when either changes. Each writes beside its target and renames
only after the digest matches, so a mismatch cannot delete the frozen file.

`evaluate` verifies what it actually used. It hashes the manifest and the preprocessing bundle
against `config.yaml`, and every model, reducer and reduced-space scaler against the digests
the validation record pinned, before it scores anything. The measured digests go into
`reports/<stage>_test_metrics.json`, so that record certifies the files this run read rather
than repeating the config.

Each rule depends only on the modules its entry point imports, so editing a plot helper rebuilds
the figures and the report and retrains nothing:

| Change | Rules rerun |
|---|---|
| `figures.py` | `figures`, `report` |
| `predict.py` or `evaluation.py` | `evaluate`, `tables`, `figures`, `report` |
| `training.py` | `train`, and everything after it |
| `baselines.py` | `baselines`, `report` |
| `stability.py` | `seed_stability`, `learning_curve`, `partition_stability`, `report` |
| `config.yaml` | every rule, because every rule reads it |

`envs/multiclass-cancer.yaml` takes every package from conda-forge, so
`envs/multiclass-cancer.linux-64.pin.txt` records all 168 of them and nothing comes from pip.
The environment uses Python 3.13.9, scikit-learn 1.7.2, TensorFlow 2.21.0 and Keras 3.15.1.
conda-forge offers no TensorFlow 2.22, so the earlier pip installation of 2.22.1 was dropped
on 2026-12-28 and the models were retrained.
The report is rendered by the shared [`../scripts/envs/report.yaml`](../scripts/envs/report.yaml),
whose lock comes from a fresh installation on 2026-12-28.

Tests run from this directory and need no dataset, but they do need the project environment:
they import TensorFlow, which `genomic-variants` does not have.

```sh
conda env create -f envs/multiclass-cancer.yaml   # once
conda activate multiclass-cancer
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

**Validation saturated.** Almost every candidate reached validation macro F1 1.000, so the
criterion could not discriminate and the tie-breaking rules of the protocols chose every
hyperparameter of all six pipelines. The published settings are defaults reached by grid
order, not selections that beat an alternative.

**The task is easy, and this is measured.** The `baselines` rule writes
`results/baseline_comparison.tsv`, four baselines scored on the frozen partitions after the
test release. A nearest centroid on all 20,531 raw features, with nothing fitted but the five
class means, makes 2 errors of 121 and ties logistic regression, the SVM and PCA. Logistic
regression on the 10 highest-variance genes reaches macro F1 0.950, one gene with four
thresholds 0.585 and the majority class 0.108. The baselines are descriptive, never competed
for selection and cannot change any released model.

**No model difference is established.** The six models make between one and three errors on
121 test samples. The confirmatory comparison could not have reached significance at that
size: with logistic regression missing two samples, even a perfect model would differ on two,
and an exact paired test on two discordant samples cannot give a two-sided p below 0.5. The
answer to the project question is **cannot be determined here**, not that the MLP is slightly
better.

**Batch or site may be confounded with tumour type.** The five types were collected and
processed by different centres. The dataset carries no batch, plate or site column, and a
random split cannot separate a technical effect from a biological one.

**What one split and one seed are worth, measured.** Three analyses added on 2026-12-29, all
descriptive: they read the frozen manifest and bundle, never replace them, and take every
hyperparameter from the released validation records.

- `results/seed_stability.tsv`, rule `seed_stability`. Refitted under 10 training seeds on the
  frozen partitions, the MLP makes 0 or 1 errors of 121 and the autoencoder pipeline 1 to 3,
  its reducer stopping anywhere between epoch 18 and 53. Seed 42 is the released run; it
  reproduces the published values exactly and is the worst seed of the set for both pipelines.
  Pinning the TensorFlow threads made the same seed reproducible, not the result independent of
  the seed.
- `results/partition_stability.tsv`, rule `partition_stability`. Repeated on 30 fresh
  stratified partitions with preprocessing refitted inside each, the four non-reduction models
  make 0 to 2 errors of 121. The MLP beats logistic regression on 5 of the 30, ties on 24 and
  loses on 1, a mean difference of -0.17 samples. That is the sampling variation the released
  single-partition comparison never had.
- `results/learning_curve.tsv`, rule `learning_curve`. With 56 training samples instead of 560
  the models still reach macro F1 0.972 to 0.993. Only when the selector is cut to 10 genes do
  they separate at all, and even there the span is 0.911 to 0.960. Nothing is monotone: the MLP
  and the SVM both score higher on 419 training samples than on all 560, and the MLP is perfect
  there.

## Status

The pipeline runs end to end and reproduces the released numbers for all six models, including
the paired bootstrap contrast.
The autoencoder was the exception until 2026-12-28. Three runs stopped at epochs 36, 34 and 31
and gave test macro F1 0.9728, 0.9861 and 0.9728, a swing of one sample, always the same COAD
sample predicted as LUAD. The cause was the size of the TensorFlow thread pools, which changes
the order in which partial sums are added. Both pools are now pinned to one thread, op
determinism is enabled and the thread count is written into every run record. Retrained under
8 CPUs and again under 2, the fit returns the same epoch, the same reconstruction losses to the
last digit and a bit-identical reduced-space scaler, so the released value repeats. The
guarantee covers the thread count, not the TensorFlow build; a saved `.keras` archive stores
modification times, so its digest changes on every rewrite while its contents do not.
Stability analyses (learning curves, alternative partitions) and external validation remain
pending. See `CLAUDE.md` for the experimental protocol.
