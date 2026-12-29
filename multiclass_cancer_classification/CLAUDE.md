# Tumor Classification from RNA-Seq Data with TensorFlow

## Objective

Investigate whether a neural network trained on gene expression data can distinguish five tumor types more accurately than regularized logistic regression. Use macro F1 as the primary metric to give each class equal weight.

The dataset contains tumor samples. This experiment does not assess cancer screening in healthy people or validate a clinical diagnostic method.

## Data Source and Validation

Use the [UCI Gene Expression Cancer RNA-Seq dataset](https://archive.ics.uci.edu/dataset/401/gene+expression+cancer+rna+seq). The reference release contains 801 samples and 20,531 gene expression features.

| Label | Tumor type |
| --- | --- |
| BRCA | Breast invasive carcinoma |
| COAD | Colon adenocarcinoma |
| KIRC | Kidney renal clear cell carcinoma |
| LUAD | Lung adenocarcinoma |
| PRAD | Prostate adenocarcinoma |

- Keep original files in `$DATA/multiclass_cancer_classification/`. Record the source URL, access date, and checksum of the downloaded archive.
- Read the first column of both `data.csv` and `labels.csv` as the sample ID. Verify that IDs are unique within each file and that both files contain the same set of IDs. Align the labels with the expression matrix by sample ID before extracting `Class`.
- Check dimensions, class labels, sample counts per class, and non-finite values. Stop with a clear error message if any check fails. Never use sample IDs or class labels as input features.
- Check the data scale before applying logarithmic transformations. Preserve the original column names. Map identifiers such as `gene_0` to gene symbols only when a documented mapping is available.

## First Experiment

1. Stratify the training, validation, and test splits by class. Start with a 70/15/15 split and a random seed of 42. Save the sample IDs for each split and reuse them across all comparisons.
2. Select the 1,000 features with the highest variance in the training set **before** standardization. Fit `StandardScaler` on the training set. Apply the same feature selection, column order, and fitted transformation to the validation and test sets.
3. Train a regularized logistic regression model with scikit-learn. Use the same inputs for the TensorFlow/Keras model.
4. Start with a multilayer perceptron (MLP) with three dense hidden layers of 256, 128, and 64 units. Use ReLU activations and dropout rates of 0.4 and 0.3 after the first and second layers, respectively. Derive the input dimension from the transformed data. Use a five-unit softmax output layer, integer labels, Adam, and `sparse_categorical_crossentropy`.
5. Use `EarlyStopping` with `monitor="val_loss"` and `restore_best_weights=True`. Select hyperparameters by validation macro F1. If using cross-validation, refit all preprocessing steps on the training portion of each fold.
6. Finalize all model configurations before evaluating on the test set. Report macro F1, accuracy, per-class precision, recall, and F1, and a confusion matrix with labeled axes. Include the sample count for each class.

Treat the split proportions, seed, and architecture as starting points. Document changes and the rationale for each comparison. Never tune the experiment based on test results.

## Suggested Project Structure

- `src/` contains reusable modules for data loading, validation, preprocessing, training, and evaluation.
- `notebooks/` contains exploratory analyses and visualizations that import functions from `src/`.
- `tests/` contains fast tests that use synthetic data and run without downloading the UCI dataset.
- `artifacts/` stores the Keras model, feature selector, scaler, input column order, and class mapping for each run.
- `reports/` contains configurations, dependency versions, metrics, and figures.

Keep raw data, Conda environments, and generated models out of Git. Document setup and execution commands in the README as they become available.

## Checks Before Completing a Change

- Test data loading with shuffled label rows and with missing or duplicate IDs.
- Verify that the splits do not overlap. Modify only the test data and confirm that the selected features and training statistics remain unchanged.
- Check that each prediction contains five probabilities that sum to 1 within numerical tolerance. Compare predictions before and after reloading the model and preprocessing pipeline.
- Run `python -m pytest -q` once the test suite is available. State which tests and experiments ran and which are still pending. Report only metrics from actual runs.

## Extensions

After the initial comparison, evaluate a support vector machine and a random forest on the same splits. To study dimensionality reduction, compare principal component analysis (PCA) with an autoencoder, fitting both on the training set alone. If using SHAP, select background samples from the training set and describe feature attributions as explanations of model predictions. Feature importance alone cannot establish causality or validate a biomarker.

## Pending analyses and figures

The project ships model-analysis figures in `plots/`, generated by the `figures` rule from
`../scripts/expression_classification/figures.py` and `generate_figures.py`. Completed:

- One-vs-rest ROC curves with AUC per class (`roc_curves.png`).
- Precision-recall curves per class (`precision_recall_curves.png`).
- MLP training history (loss and validation loss by epoch) (`mlp_training_history.png`).
- Comparative bar chart of macro F1 and accuracy across all models (`model_comparison.png`).
- Per-class precision, recall, and F1 bar charts side by side by model (`per_class_*.png`).
- Calibration / reliability diagrams (`calibration.png`) and predictive-probability histograms (`probability_histogram_*.png`).
- PCA scree plot / explained variance (`pca_scree.png`).
- Top-gene importance for the 1,000 variance-selected features (`top_features_variance.png`) and PCA component loadings (`pca_component_loadings.png`).

Completed on 2026-12-29, as stage 7 items D, E and F of the audit remediation. Three leaf
rules, `seed_stability`, `learning_curve` and `partition_stability`, writing the matching
`results/*.tsv`, `reports/*.json` and `plots/*.png`:

- Learning curves (performance vs. training-set size, and vs. the number of genes kept).
- Stability across alternative stratified partitions (30 of them, preprocessing refitted
  inside each).
- Training-seed variability of the MLP and the autoencoder, which the list did not ask for but
  the audit did.

Still pending:

- SHAP summary plots, only if SHAP is adopted; background samples must come from the training set and attributions must be framed as explanations, not causal evidence.

No model configuration or preprocessing step may be changed based on these figures after test evaluation.

## Agent coordination

The main assistant serves as project orchestrator.
Follow [agent contracts](reports/agent_contracts.md) when delegating implementation.
At most three delegated agents may run concurrently.
Respect assigned file ownership and shared interface contracts.
The orchestrator releases final test evaluation.
All repository content and GitHub communication must use English.

## Structure decisions

Approved on 2026-12-28:

- Create the scaffold described in `README.md`.
- Store raw inputs under `$DATA/multiclass_cancer_classification/`.
- Keep final tables in `results/`, figures in `plots/`.
- Keep `CLAUDE.md` tracked.

Standardized on 2026-12-28, second session. The earlier decision to keep reusable modules in
`src/` and the open question about execution orchestration were both settled:

- The project is a Snakemake pipeline. `Snakefile` covers split, preprocessing, the three
  training stages, evaluation, tables, figures and the report. `rule all` builds
  `reports/report.html`.
- Reusable modules moved to the repository-level `scripts/expression_classification/`.
  `src/` no longer exists. `conftest.py` puts `../scripts` on `sys.path` for the tests.
- Every parameter is in `config.yaml`: dataset directory, expected shape, classes, split
  fractions and seed, feature count, candidate grids, reduction size, bootstrap settings and
  the frozen digests.
- `results/` holds six `.tsv` tables. The selection and test records moved to `reports/`
  as JSON, because `results/` takes tables only.
- The empty `notebooks/` folder was removed.
- Every package of `multiclass-cancer` comes from conda-forge, so its pin file is complete.
  TensorFlow moved from pip 2.22.1 to conda-forge 2.21.0 and Keras from 3.16.0 to 3.15.1,
  because conda-forge offers no 2.22. The models were retrained in that environment.
  The report uses the shared `../scripts/envs/report.yaml`.

Reproduction on 2026-12-28, after the move:

- `data/split_manifest.json` reproduced byte-for-byte, SHA-256 `2b31dea1…`.
- The preprocessing bundle reproduced its content exactly, but its file digest changed from
  `42a88356…` to `d7759b9b…`, because joblib stores the class module path, which moved from
  `src.preprocessing` to `expression_classification.preprocessing`. Selected columns, indices
  and scaler statistics were verified bit-identical. `config.yaml` records the new digest and
  the reason.
- Logistic regression, MLP, SVM, forest and PCA reproduced their released test metrics and the
  paired bootstrap contrast exactly. Parameter differences stay at floating-point noise,
  below 1e-13.
- The autoencoder was **not** deterministic. Three runs stopped at epochs 36, 34 and 31 and
  gave test macro F1 0.9728, 0.9861 and 0.9728. The error that moves is always the same COAD
  sample predicted as LUAD. The last two runs used TensorFlow 2.22.1 and 2.21.0, so the swing
  was not a version effect. **Fixed later the same day, in stage 4 of the audit remediation**:
  the cause was the size of the TensorFlow thread pools, both are now pinned to one thread with
  op determinism on, and the thread count is written into every run record. Retrained under
  8 CPUs and again under 2, the fit gives epoch 31 both times with identical losses and a
  bit-identical reduced-space scaler, so the released 0.9728 now repeats. The guarantee covers
  the thread count, not the TensorFlow build.
- The MLP reproduced its test metrics under both TensorFlow versions.

Backups: `~/backup-multiclass-structure-20261228-112845/` (scaffold stage) and
`~/backup-standardize-2026-12-28/` (this stage, with `before.json`, a git bundle of all
branches and an archive of every file outside git).
