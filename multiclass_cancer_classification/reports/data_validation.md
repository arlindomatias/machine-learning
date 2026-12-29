# Initial data validation

Validation date: 2026-12-28.
Source: [UCI Gene Expression Cancer RNA-Seq](https://archive.ics.uci.edu/dataset/401/gene+expression+cancer+rna+seq).
Original download date: unknown.
Original archive checksum: unavailable.
Raw file checksums: `../data/raw_checksums.sha256`.

The local raw files match their recorded SHA-256 checksums.
Both files have unnamed first columns containing sample IDs.
Identifiers are unique and match between files.
Labels were aligned using sample IDs.
The expression matrix contains 801 samples and 20,531 features.
All expression values are numeric and finite.
Observed expression values range from 0 to 20.7788287118.
No complete duplicate expression profiles were detected.
The expression scale requires further investigation before any transformation.
No gene symbol mapping was available or applied.

> **Note added 2026-12-28, after the repository audit (DAT-003, DAT-004).**
>
> **The scale question above is closed: the values are already on a logarithmic scale, and no
> transformation was applied.** The evidence, all measured on the raw `data.csv`:
> values span 0 to 20.7788, 14.2 per cent of them are exactly zero, row sums run from 120,970
> to 145,247, and only 12 of 801 samples hold any value above 20. The same matrix read as raw
> counts would reach 2^20.7788, about 1.8 million, for a single gene in a row summing to
> 145,000, which is impossible. For comparison, the `log2(RSEM + 1)` matrix of this
> repository's TCGA-BRCA project spans 0 to 20.9784 with 14.3 per cent zeros. The inference
> that the UCI release applied the transform is consistent with the numbers but **was not
> verified against the source publication**, so it is recorded as a reading of the data, not
> as a documented property of the dataset.
>
> **The last line of this document is out of date.** It described the state before any model
> ran. All six models have since been trained and scored once on the frozen test partition.
> The current records are `initial_test_metrics.json`, `extension_test_metrics.json` and
> `reduction_test_metrics.json` in this folder, and the released tables are in `../results/`.

| Class | Total | Training | Validation | Test |
| --- | ---: | ---: | ---: | ---: |
| BRCA | 300 | 210 | 45 | 45 |
| COAD | 78 | 54 | 12 | 12 |
| KIRC | 146 | 102 | 22 | 22 |
| LUAD | 141 | 99 | 21 | 21 |
| PRAD | 136 | 95 | 20 | 21 |
| Total | 801 | 560 | 120 | 121 |

The proposed split uses stratification and seed 42.
Rounding yields 560 training, 120 validation, and 121 test samples.
The partition IDs are frozen in `../data/split_manifest.json`.
Manifest SHA-256: `2b31dea12a714a19607e25945bb99437f8c58aa7a5584ce2b213c6ec3e1cc0e2`.
The manifest records both source checksums and class counts.
No model training or test evaluation has occurred.
