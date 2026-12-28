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
