# Reduction pipeline release checks

Verified at 2026-12-28 16:16:43 UTC.
These checks preceded exploratory reduction test evaluation.

- `load_dataset` rechecked both raw file checksums.
- `verify_frozen_inputs` confirmed training and validation IDs.
- Manifest and preprocessing hashes matched frozen records.
- An independent PCA fit used only frozen training samples.
- Its mean and 50 components matched the persisted PCA.
- Mean tolerance was 1e-10; component tolerance was 1e-9.
- Autoencoder internal IDs exactly covered frozen training IDs.
- Internal groups contained 504 and 56 disjoint samples.
- Both reduced-space scalers recorded 560 fitted samples.
- Their means and variances matched reduced training features.
- All reducer, scaler, and classifier hashes matched validation records.
- Both pipelines were reloaded twice.
- Reloaded validation probabilities agreed within 1e-6.
- Reloaded validation macro F1 matched recorded values of 1.0.
- The original training command also checked reload equivalence.
- No test expression or labels entered these release checks.

These checks support reproducibility of the saved pipelines.
They cannot replace external confirmation of generalization.
The orchestrator released descriptive test evaluation after review.
