# CLAUDE.md

TCGA-BRCA tumor vs. normal classification, run as a Snakemake workflow (see `README.md` for data, usage and
pipeline). The R scripts are shared and live in `../scripts/classification/`. Everything specific to this dataset
belongs in `config.yaml`, not in the scripts.

## Generic input contract (implemented)

Implemented in ae5cd4f (column renames) and the commit after it. The user-facing documentation is now
`../scripts/classification/README.md`; the proposal below is kept for its rationale. Differences from the proposal:
- The project Snakefile must define `rule all: input: rules.all_outputs.input`. Snakemake restores the default target
  after an `include:`, so a default target defined in `workflow.smk` is ignored.
- Samples are not re-sorted in `prepare`. Sorting would change the BRCA split, because the Firehose order is not
  alphabetical. The split depends on input order, and this is documented.
- Extra config keys: `feature_name` (report wording) and `report.sample_columns`.
- Verified: BRCA outputs identical (only `samples.csv` column order changed, to the contract order). Exporting BRCA
  as a generic matrix + sample sheet + annotation and running it through the `matrix` adapter (with `classes.map`
  and copy_number disabled) gave identical expression, split and results.
- Still open: test with a real second dataset (ideally a GEO microarray).

## Proposal: generic input contract

### Goal

Make `../scripts/classification/` reusable for other binary classification datasets (GEO microarrays, count
matrices, other TCGA cohorts) by editing only a project's `config.yaml`. Today everything from `02_split.R`
onwards depends on three TCGA-specific assumptions:

- the sample metadata come from the TCGA barcode (`sample_metadata()`);
- feature ids have the form `SYMBOL|ENTREZ` (`split_gene_ids()`);
- the expression file is in the Firehose RSEM layout and always needs `log2(x + 1)`.

### The contract

The `prepare` step is the only dataset-specific step. It writes three files, and every later step reads only
these three:

**`data/expression.rds`**: numeric matrix.
- Rows are samples, named by `sample_id`, in the same order as `samples.csv`.
- Columns are features, named by `feature_id`.
- Values are already on the analysis scale (for example log2). No `NA`, `NaN` or `Inf`.
- Row and column names are unique.

**`data/samples.csv`**: one row per sample in the matrix.

| Column | Required | Meaning |
|---|---|---|
| `sample_id` | yes | Unique id, equal to the matrix row names. |
| `group` | yes | Unit that must not be split between train and test (patient, donor). Equal to `sample_id` when samples are independent. |
| `class` | yes | One of `classes.negative` / `classes.positive`. Samples with any other label are dropped by `prepare`, which logs how many were dropped. |
| `set` | no | `train` / `test`. If present, `split` uses it instead of drawing a random split (for a predefined or external validation set). |
| others | no | Passed through unchanged (e.g. `batch`, `tissue`, TCGA `type_code`). They are available to the report and to optional modules. |

**`data/features.csv`**: one row per matrix column.

| Column | Required | Meaning |
|---|---|---|
| `feature_id` | yes | Equal to the matrix column names. |
| `symbol` | yes | Label used in tables and plots. Defaults to `feature_id` when the adapter has no annotation. |
| `entrez` | no | Entrez Gene id, `NA` if unknown. Required only by the enrichment module, which uses the non-missing ones. |

`prepare` ends by calling `validate_inputs()` (in `00_common.R`), which checks all of the above and stops with a
clear message. Downstream scripts read the files with `read_expression()`, `read_samples()` and `read_features()`.

### Adapters

`01_prepare.R` becomes a thin driver, like `04_classification.R`:
1. Source `inputs/<input.format>.R`. The adapter defines
   `load_input(icfg, raw_dir) -> list(X, samples, features)` on the raw scale.
2. Map raw class labels with `classes.map`, then drop unmapped samples.
3. Apply `input.transform`.
4. Validate and write the three files.

| Format | Content | Samples / features |
|---|---|---|
| `firehose_rsem` | Current behaviour: Firehose level-3 RSEM file. | Samples from the TCGA barcode: `group` = patient, `class` from the sample-type code, `type_code` kept. Features from `SYMBOL\|ENTREZ`. |
| `matrix` | Any delimited matrix, features × samples or samples × features (`orientation`). | Sample sheet file with a column mapping (required). Feature annotation file with a column mapping (optional). |

Later formats, only when a dataset needs them: `geo_series_matrix`, raw counts.

Transforms: `log2p1` (log2(x + 1)) and `none` (data already on log scale, e.g. microarrays). Later: `logcpm`
for counts.

### Config schema

```yaml
dataset: TCGA-BRCA
title: "Breast invasive carcinoma: tumor vs. normal tissue"
description: >            # Markdown for the report's data section (replaces the TCGA text in report.py)
  TCGA BRCA level-3 data from the Broad GDAC Firehose ...

input:
  dir: TCGA-BRCA          # under $DATA
  format: firehose_rsem   # firehose_rsem | matrix
  transform: log2p1       # log2p1 | none
  expression: BRCA.rnaseqv2__..._data.txt

# Same block for a GEO microarray:
# input:
#   dir: GSE12345
#   format: matrix
#   transform: none
#   expression: GSE12345_matrix.tsv
#   orientation: features_x_samples
#   samples:  {file: samples.tsv,  columns: {sample_id: geo_accession, group: patient, class: tissue}}
#   features: {file: GPL570.tsv,   columns: {feature_id: ID, symbol: Gene Symbol, entrez: ENTREZ_GENE_ID}}

classes:
  negative: Normal
  positive: Tumor
  map: {}                 # optional raw label -> class, e.g. {"normal breast tissue": Normal}
  colors: {Normal: "#1f77b4", Tumor: "#d62728"}

modules:                  # optional steps; disabled ones are skipped by the Snakefile and the report
  clustering:  {enabled: true, methods: [kmeans, pam], k: 2, nstart: 20}
  enrichment:  {enabled: true, organism: human, padj_cutoff: 0.05, show_category: 30}
  copy_number: {enabled: true, file: BRCA.snp__..._seg.seg, gain_loss_threshold: 0.2,
                example_sample: TCGA-A8-A06R-01A-11D-A011-01}   # firehose_rsem only
```

`feature_selection`, `split`, `models`, `evaluation` and `seed` stay as they are.

### Downstream changes

- **Naming.** `barcode` becomes `sample_id` and `patient` becomes `group`. `gene_id` becomes `feature_id` in code.
  Output column names change accordingly; the values do not.
- **`split_gene_ids()`** is removed. Symbols and Entrez ids come from merging `features.csv` (`02`, `03`, `04`, `07`).
- **`02_split.R`.** Strata = "group contains a negative-class sample", which generalizes "patient has a normal".
  It reproduces the current BRCA split exactly, because no BRCA patient has only normal samples (981 tumor-only,
  112 tumor + normal). Uses `set` from the sample sheet when present.
- **`07_enrichment.R`.** `organism` comes from config. The universe is every feature with an Entrez id.
- **`08_copy_number.R`** stays Firehose-specific. It is enabled per project and documented as such.
- **`report.py`.** The data section comes from `description` plus generic counts from `samples.csv`. Sections of
  disabled modules are omitted. Captions no longer assume kNN models or TCGA sample codes.
- **Snakefile.** The rules move to a shared `../scripts/classification/workflow.smk`. A project's Snakefile becomes
  `configfile: "config.yaml"` + `include:`. Rules for disabled modules are not added to `all` or `report`. The conda
  envs move next to the shared workflow.

### Out of scope

- Multiclass problems. Metrics, glmnet, SVM orientation, DLDA and xgboost assume two classes. `validate_inputs()`
  fails if the config does not define exactly two classes.
- Normalization beyond a fixed transform (batch correction, VST). Do it before the data enter the pipeline, or
  add a transform when a dataset needs it.

### Acceptance

1. BRCA re-run: every numeric result identical to the current one (only renamed columns differ).
2. A second, real dataset in the `matrix` format (ideally a GEO microarray) runs end to end with only a new
   `config.yaml` and its sample sheet.

## Planned work: more classification models

### Context

The current models (kNN k=1/k=5/all genes, random forest, balanced random forest) are already at the ceiling:
balanced accuracy is 0.982–0.998 and AUC is ≥ 0.994. The test set has only 34 normals, so the models differ by
1–2 samples. New models are worth adding for different inductive biases and for interpretability (sparse gene
signatures), not to raise accuracy.

### Models to add (priority order)

| Model | R package | Notes |
|---|---|---|
| Penalized logistic regression (LASSO / elastic net) | `glmnet` | Top priority. `cv.glmnet` tunes λ on the training set only, so it can use `n_features: all`. Gives a sparse signature and proper probabilities. |
| SVM (linear and radial) | `e1071` | Use `class.weights` for the class imbalance. The linear kernel exposes per-gene weights. |
| Nearest shrunken centroids | `pamr` | Built for expression data. Produces a gene list that can be compared with BSS/WSS. |
| Gradient boosting | `xgboost` | The counterpart to the random forest. Use `scale_pos_weight` for the imbalance. |
| DLDA / naive Bayes | `sparsediscrim` / `e1071` | Simple baselines. DLDA did well with BSS/WSS in Dudoit et al. (2002). |

Start with `glmnet` (LASSO + elastic net) and linear SVM.

### Script layout

Split `04_classification.R` into an orchestrator and one file per method:

```
scripts/classification/
├── 04_classification.R    # orchestrator: data → fit_model() → metrics → figures (same for every model)
└── models/
    ├── knn.R
    ├── random_forest.R
    ├── glmnet.R
    ├── svm.R
    ├── pamr.R
    ├── xgboost.R
    └── dlda.R
```

Each `models/<method>.R` defines one function with a fixed interface:

```r
fit_model <- function(X_train, y_train, X_test, mcfg, pos) {
  # ...
  list(
    fit      = <fitted object>,       # saved to data/models/<id>.rds
    prob_pos = <numeric>,             # P(positive class) for each test sample
    pred     = <character/factor>,    # predicted class for each test sample
    genes    = <data.table or NULL>   # gene_id + weight, if the method has per-gene weights
  )
}
```

`04_classification.R` sources `models/<mcfg$method>.R` and calls `fit_model()`. It keeps everything that must be
identical across models: loading, gene selection from the training-set ranking, metrics (sensitivity,
specificity, balanced accuracy, AUC), the confusion matrix and its plot, and the per-gene table and plot when
`genes` is not `NULL`. kNN standardization (training-set mean/sd) moves into `models/knn.R`.

### Per-gene output

Generalize the random forest's `<id>_importance.{tsv,png}` into `<id>_genes.{tsv,png}` for every method that has
per-gene weights. Columns: `model, gene_id, symbol, entrez, weight, abs_rank`.

| Method | Weight |
|---|---|
| random_forest | permutation importance as `importance()` returns it, scaled by its standard error (a z score), not a decrease in accuracy |
| glmnet | non-zero coefficients at `lambda.1se` |
| svm (linear) | hyperplane weight |
| pamr | shrunken centroid difference |
| xgboost | gain |
| knn, svm (radial), dlda | none |

Renaming `importance` to `genes` requires updating `report.py` and the `report` rule.

### Snakefile

Replace `classify_knn` / `classify_random_forest` with two rules split by capability. Both run
`04_classification.R`:

- `classify`: models without per-gene weights.
- `classify_with_genes`: the same outputs plus `<id>_genes.{tsv,png}`.

Decide membership from the model config, e.g. `method in {random_forest, glmnet, pamr, xgboost}` or
`method == svm and kernel == linear`. Add `models/<method>.R` as an `input` so that editing a method file
re-runs its models. Add `models/*.R` to the `report` rule's `code` list.

New `config.yaml` entries, for example:

```yaml
  lasso:
    method: glmnet
    alpha: 1
    n_features: all
  elastic_net:
    method: glmnet
    alpha: 0.5
    n_features: all
  svm_linear:
    method: svm
    kernel: linear
    n_features: 100
```

Add the new packages to `envs/ml.yaml` and regenerate `envs/ml.linux-64.pin.txt`.

### Order of work

1. Done (96c10e0): refactor into `models/`. kNN/RF outputs were byte-identical before and after.
2. Done (9f4a68d): `glmnet` (lasso, elastic_net), `svm` (linear, radial), `pamr`, `xgboost`, `dlda`.

Implementation notes:
- `pamr` must train on class-balanced data (`balanced: true`, the default). Otherwise the size-weighted
  overall centroid sits on the tumor centroid, shrinkage moves only the normal centroid, and CV picks
  threshold 0 (all 20k genes). Balanced, it keeps 7 genes. The threshold is chosen by balanced CV error.
- `r-xgboost` is pinned to the CPU build (`=*=cpu*`) because the default pulls CUDA and nccl.
- The pin file was regenerated by installing the new packages with `--freeze-installed` on top of the old
  pin, so existing package versions did not change.
- In the report, each model's "Show code" includes `models/<method>.R` through a
  `# <figure name="method_<method>">` block.

### Later methodological improvements

- ~~Repeated, patient-grouped cross-validation (e.g. 5×5) instead of a single 70/30 split, so models can be
  separated with variability estimates.~~ **Done on 2026-12-29** as stage 7 item B of the audit remediation, as
  repeated splits rather than cross-validation: the `repeated_splits` rule redraws the patient-level split 20
  times, refits all 12 models inside each and writes `results/repeated_splits/`. It is descriptive and a leaf,
  and the released split keeps every published number. The answer is that **the models cannot be separated**:
  the top place changes with the split and the spread of a single model is wider than the spread between model
  medians.
- Performance as a function of `n_features` (5, 10, 20, 50, 100). Done for the multiclass project in the same
  stage (`learning_curve`); not done here.
- A harder task on the same data, e.g. PAM50 subtypes among tumors.
