# Scientific decisions

## 2026-12-18 — Phase 2 acquisition and linkage

The user approved proceeding with the five recommendations following independent
review. The orchestrator accepted phase 1. The approved scope is limited to
the following decisions from [protocol v2](protocol.md) (MLflow documentation
run `8ed7a28ea80a47f7b731461074023daa`):

1. Acquire `B3DB/B3DB_classification.tsv` at commit
   `75dab1cc607bb7a03f3de5c576cffd223e767844`. Exclude the separate 2025
   addition; establish counts from the actual file.
2. Keep A and B identifiable in the primary cohort. Reserve C exclusively
   for transfer evaluation after freezing the pipeline; D for conflict audit
   only. This separates known thresholds from unknown or disputed labels.
3. Preserve published binary classes. The target is agreement with the B3DB
   benchmark, not a direct measurement of human permeability. Represent
   aggregate labels separately from primary experimental observations.
4. Use PubChem only for CID, InChI, full InChIKey and stereo-aware SMILES.
   Check structural agreement. Quarantine ambiguous, discordant or unmatched
   records and retain original records and reasons to prevent false links.
5. Do not use intact `BBB_Martins` as independent validation because its
   sources overlap with B3DB.

These decisions govern the source manifest, compound and evidence tables,
linkage QC and dataset tracking. Other proposals in the draft remain open.
