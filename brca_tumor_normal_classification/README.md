# TCGA-BRCA: tumor vs. normal classification

Machine learning on the TCGA breast cancer cohort (TCGA-BRCA). The project holds only `config.yaml` and a short
`Snakefile`; the workflow and scripts are shared in [`../scripts/classification/`](../scripts/classification). That
folder's README documents the input contract, the input formats and every config key.

- **Feature selection.** Genes are ranked by the between/within-group sum-of-squares ratio (BSS/WSS).
- **Classification.** Tumor vs. normal tissue from RNA-seq expression.
  - Every model listed under `models:` in `config.yaml` is trained and evaluated separately.
  - Each model's outputs are named after its id.
- **Clustering.** k-means and PAM on the top genes.
- **Enrichment.** Reactome over-representation of the top genes.
- **Copy number.** Somatic copy-number alteration burden.

**Report:** [arlindomatias.github.io/machine-learning/brca_tumor_normal_classification/reports/report.html](https://arlindomatias.github.io/machine-learning/brca_tumor_normal_classification/reports/report.html). It covers every step, has one section per model, and shows the plot code.

## Data

Broad GDAC Firehose level-3 files (stddata), stored outside the repository in `$DATA/TCGA-BRCA/`:

| File | Content |
|---|---|
| `BRCA.rnaseqv2__illuminahiseq_rnaseqv2__unc_edu__Level_3__RSEM_genes_normalized__data.data.txt` | RSEM-normalized gene expression, 20,531 genes × 1,212 samples (1,100 tumor, 112 normal) |
| `BRCA.snp__genome_wide_snp_6__broad_mit_edu__Level_3__segmented_scna_minus_germline_cnv_hg19__seg.seg` | Somatic copy-number segments (log2 ratio), Affymetrix SNP 6.0, germline CNVs removed |

They are read with the `firehose_rsem` input format. The class comes from the TCGA barcode: sample-type codes `01`–`09`
are tumors and `10`–`19` are normals. A group is a TCGA participant (patient).

### Provenance of the raw files

| | Expression | Copy-number segments |
|---|---|---|
| SHA-256 | `9a87176da671143a4669a4da2e5dd96e2f5d1fda1ca6fef571ecc54d31e0ac35` | `ec2cb80391d8b428ea2ea4fd330fbebfc8f6b5c6d2d5e1a05d01cd323451a982` |
| Size | 212,145,748 bytes | 17,461,970 bytes |
| Local file date | 2026-11-14 | 2026-11-14 |

Both digests are in `config.yaml`, under `input.sha256` and `modules.copy_number.sha256`, and the `prepare` and
`copy_number` rules stop when the file on disk does not match. Every published result was computed from these two
files. **The stddata release and the download URL were not recorded at the time and are not reconstructed here**;
the file date above is the modification time of the local copy, which is the only evidence left. Record both for a
new dataset: the file names carry no release token, and a different Firehose release would otherwise be read
silently.

## Usage

```bash
export DATA=/path/to/datasets          # holds TCGA-BRCA/, read by the workflow at parse time
conda activate genomic-variants        # Snakemake 9.24.0; see the repository README
snakemake -n --use-conda --conda-frontend conda    # dry-run
snakemake --use-conda --conda-frontend conda --cores 2
```

`DATA` is not optional: the workflow reads it while Snakemake parses the Snakefile, so even a dry-run stops with
`KeyError: 'DATA'` without it.

R runs in `../scripts/classification/envs/ml.yaml` (env `ml`), pinned by `ml.linux-64.pin.txt` in the same folder.
The report uses `envs/report.yaml` there.

### Adding or changing a model

Add an entry under `models:` in `config.yaml`:

```yaml
models:
  knn_k3:
    method: knn            # knn | random_forest | glmnet | svm | pamr | xgboost | dlda
    k: 3
    n_features: 100        # top training-set BSS/WSS genes, or "all"
```

Snakemake then runs only the new model and rebuilds the comparison and the report. Existing models are left untouched.
Editing an existing model's options reruns that model, and only that model: every rule declares the config subset
its script reads, so a changed setting cannot leave stale results beside a new report. See
[the shared README](../scripts/classification/README.md) for the full trigger table.
The options of each method are documented at the top of its file in
[`../scripts/classification/models/`](../scripts/classification/models).

To add a new method, see [`../scripts/classification/README.md`](../scripts/classification/README.md#models).

## Pipeline

| Rule | Script | Main outputs |
|---|---|---|
| `prepare` | `01_prepare.R` + `inputs/firehose_rsem.R` | `data/expression.rds`, `data/samples.csv`, `data/features.csv` (the input contract) |
| `split` | `02_split.R` | `data/train_test_split.csv`, `results/classification/bss_wss_ranking_train.tsv` |
| `feature_selection` | `03_feature_selection.R` | `results/feature_selection/top_genes_full_cohort.tsv`, `plots/feature_selection/heatmap_top_genes.png` |
| `classify`, `classify_with_genes` (one job per model) | `04_classification.R` + `models/<method>.R` | `results/classification/<model>_{predictions,metrics,confusion_matrix}.tsv`, `plots/classification/<model>_confusion_matrix.png`, `data/models/<model>.rds`; methods with per-gene weights also write `<model>_genes.{tsv,png}` |
| `compare_models` | `05_compare_models.R` | `results/classification/{model_comparison,bootstrap_ci,pairwise_tests,misclassified_samples}.tsv`, `plots/classification/{model_comparison,roc_curves,calibration,misclassified_samples}.png` |
| `clustering` (one job per method) | `06_clustering.R` | `results/clustering/<method>_{assignments,contingency}.tsv`, `plots/clustering/<method>_clusplot.png` |
| `enrichment` | `07_enrichment.R` | `results/enrichment/reactome{,_sensitivity,_variants}.tsv`, `plots/enrichment/reactome_{dotplot,emapplot}.png` |
| `copy_number` | `08_copy_number.R` | `results/copy_number/per_sample.tsv`, `plots/copy_number/fraction_genome_altered.png` |
| `baselines` | `09_baselines.R` | `results/baselines/{baselines,single_feature_scan,top_single_features}.tsv` |
| `design` | `10_design.R` | `results/design/{covariate_confounding,mixed_level_models}.tsv` |
| `repeated_splits` | `11_repeated_splits.R` | `results/repeated_splits/{per_split,summary}.tsv`, `plots/repeated_splits/balanced_accuracy.png` |
| `composition` | `12_composition.R` | `results/composition/{performance,axis_summary}.tsv`, `plots/composition/balanced_accuracy.png` |
| `session_info`, `report` | `session_info.R`, `report.py` | `reports/sessionInfo.txt`, `reports/report.html` |

Scripts are in `../scripts/classification/`. Rules are defined in its `workflow.smk`. Logs are written to `logs/`.

## Methods

- **Expression scale.** `log2(RSEM + 1)` (`input.transform: log2p1`).
- **Train/test split.** 70/30 by patient, stratified by whether the patient has a normal sample.
  A patient's tumor and normal never fall on different sides.
- **Training-set fitting only.** Gene selection (BSS/WSS) and kNN standardization are fit on the training set.
- **Evaluation.** On the test set (tumor = positive), settings under `evaluation:` in `config.yaml`:
  - Classification: sensitivity, specificity, balanced accuracy, PPV, NPV and MCC. These are used because the classes
    are imbalanced (~10 tumors per normal).
  - Ranking: ROC AUC, plus PR AUC with the normal (rare) class as the class of interest.
  - Probabilities: Brier score, log loss and calibration curves.
  - Uncertainty: patient-level bootstrap intervals (the same resamples for every model) and Wilson intervals for
    sensitivity and specificity.
  - Model vs. model: exact McNemar and DeLong tests for every pair, Holm-adjusted.
  - Error analysis: the test samples each model misclassifies.
  - Baselines (`baselines:` in `config.yaml`): the majority class, the best single gene with one threshold and
    hand-written marker scores, all on the same test patients. They measure how much of the separation needs no
    model. SPRY2 alone, with a threshold chosen on training rows, reaches balanced accuracy 0.985, and 59 of
    20,228 genes pass 0.95 on their own. The baselines were added on 2026-12-28 after a repository audit; they are
    descriptive, competed for nothing and changed no published result.
- **Technical confounding, measured** (`modules.design` in `config.yaml`). Plate and tissue source site are
  unbalanced between the classes: 26 of 43 plates hold no normal sample and carry 609 tumours, and 34 of 40
  source sites hold no normal and carry 701. Each covariate is therefore scored as a classifier on its own, with
  no expression value at all: the plate reaches balanced accuracy 0.760 and the source site 0.807, against 0.982
  to 0.998 for the models. On the test samples whose plate holds both classes (158 tumour, 31 normal) the twelve
  models keep 0.978 to 0.997, so **the confounding does not explain the result**. A technical difference that
  follows the tissue type itself is not excluded and cannot be here, because every normal is adjacent tissue.
  Added on 2026-12-28 after a repository audit; it reads the saved predictions and refits nothing.
- **One split is not a result** (`modules.repeated_splits` in `config.yaml`). The published comparison rests on a
  single patient-level split. The `repeated_splits` rule redraws that split 20 times, ranks the genes and refits
  all 12 models inside each one, and scores that split's own test patients. Over the 20 splits the top balanced
  accuracy is reached by 8 different models; the widest range of a single model is 0.104 (xgboost) against a
  0.029 span between model medians, and specificity is 1.000 in 97 of the 240 fits. **The models cannot be
  separated on this task**, which is what the pairwise tests on the released split already implied. The released
  split is not among the replicates and keeps every published number. Added on 2026-12-29 after a repository
  audit; descriptive, a leaf rule, nothing tuned.
- **Is it composition?** (`modules.composition` in `config.yaml`). Bulk tumour and adjacent normal tissue differ
  in what they are made of as well as in cell state, and a hand-written adipose marker score alone reaches 0.926
  balanced accuracy. The `composition` rule scores each marker axis, regresses it out of every gene with
  training-set coefficients, recomputes the ranking and refits all 12 models. With all four axes removed at once,
  AUC still runs 0.888 to 0.998 for 10 of the 12 models, so **the separation is not reducible to these axes**. Two
  penalized fits degenerate to the majority rule, which the report names as a fitting outcome rather than a merging
  of the classes. The `none` variant must return the released metrics and the rule stops if it does not. Added on
  2026-12-29 after a repository audit; descriptive, a leaf rule, nothing tuned, and it is not a purity correction.
- **Descriptive steps.** The full-cohort ranking is used only by the heatmap, clustering and enrichment.
- **Enrichment sensitivity.** The pathway list depends on two choices, and both are published in
  `results/enrichment/reactome_sensitivity.tsv`. Universe: 23 pathways over all 20,531 annotated genes against 13
  over the 18,634 detected in at least 20 per cent of samples. Direction: the 35 genes higher in tumour give 56
  pathways and the 65 lower give none, so the whole signal comes from the minority of the list. The primary
  analysis, all genes and both directions pooled, is unchanged.
