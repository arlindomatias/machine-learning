# Multiclass tumor classification

Compare TensorFlow models against regularized logistic regression.
Classify five tumor types using RNA-seq expression.
Use macro F1 as the primary metric.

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

| Directory | Contents |
| --- | --- |
| `data/` | Input metadata and intermediate data |
| `src/` | Reusable Python modules |
| `notebooks/` | Exploratory analyses importing project modules |
| `tests/` | Fast tests using synthetic data |
| `artifacts/` | Models and fitted preprocessing objects |
| `results/` | Final result tables |
| `plots/` | Figures |
| `reports/` | Reports, configurations, and dependency records |
| `envs/` | Environment definitions and locks |

## Coordination

The main assistant orchestrates three specialized agents.
See [agent contracts](reports/agent_contracts.md) for responsibilities and interfaces.
All repository content and GitHub communication must use English.

## Data validation

Use Python with pandas, NumPy, scikit-learn, and pytest.
Set `DATA` to the parent directory of the raw dataset.
Run validation tests from this project directory:

```sh
python -m pytest -q
```

`src/data.py` validates checksums, sample IDs, and expression data.
It creates reproducible, stratified sample ID partitions.
Frozen partitions are recorded in `data/split_manifest.json`.
See [validation findings](reports/data_validation.md) for counts and provenance.
`src/preprocessing.py` selects training-only features and standardizes them.
See [preprocessing verification](reports/preprocessing.md) for the fitted bundle.
Do not access test outcomes during model selection.

## Initial comparison

The [frozen protocol](reports/initial_comparison_protocol.md) defines candidate models.
It also defines selection, test release, and uncertainty estimation.
Create the Conda environment from the verified specification:

```sh
conda env create -f envs/multiclass-cancer.yaml
conda activate multiclass-cancer
python -m pytest -q
```

The environment uses Python 3.13.9.
Its TensorFlow version is 2.22.1.
Conda installs scientific packages from conda-forge.
TensorFlow and Keras come from pip inside the Conda environment.
Exact Conda package URLs are recorded in `envs/multiclass-cancer.linux-64.pin.txt`.
The environment stays outside Git.

## Figure generation

`scripts/generate_figures.py` regenerates all model-analysis figures from the frozen artifacts (models, preprocessing bundle, split manifest). It requires the `DATA` environment variable and the `multiclass-cancer` Conda environment:

```sh
export DATA=/path/to/datasets
conda activate multiclass-cancer
PYTHONPATH=. python scripts/generate_figures.py
```

Figures are written to `plots/`:

- `roc_curves.png` — one-vs-rest ROC with AUC per class
- `precision_recall_curves.png` — precision-recall curves with average precision per class
- `mlp_training_history.png` — MLP training and validation loss by epoch
- `model_comparison.png` — macro F1 and accuracy across all models
- `per_class_precision.png`, `per_class_recall.png`, `per_class_f1.png` — per-class metrics by model
- `calibration.png` — reliability diagrams per class
- `probability_histogram_*.png` — predicted-probability histograms per class
- `pca_scree.png` — PCA explained variance (scree plot)
- `pca_component_loadings.png` — top features contributing to PC1 and PC2
- `top_features_variance.png` — top 25 genes by training-set variance
- `*_confusion.png` — labeled confusion matrices (previously existing)

## Implementation status

Data validation, splits, and preprocessing are implemented.
Model selection and evaluation functions are implemented.
Initial models completed training and validation selection.
See [training findings](reports/initial_training.md).
The [initial comparison](reports/initial_comparison.md) reports final test results.
The [SVM and forest protocol](reports/svm_forest_protocol.md) defines extensions.
Their test comparisons are exploratory, not confirmatory.
See the [extension findings](reports/extension_comparison.md).
The [reduction protocol](reports/reduction_protocol.md) specifies PCA and autoencoder comparisons.
See the [reduction findings](reports/reduction_comparison.md).
Model-analysis figures (ROC, PR, training history, calibration, comparison, scree, feature importance) are implemented in `src/figures.py` and generated by `scripts/generate_figures.py`.
Stability analyses (learning curves, alternative partitions) and external validation remain pending.
See `CLAUDE.md` for the experimental protocol.
