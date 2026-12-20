# Phase 6 — Passive permeability screen (descriptive only)

**2026-12-20 · Published methods/metadata only · No record download, holdout, modeling, or training recommendation**

Scope: `PAMPA_NCATS` (TDC/NCATS) and PerMM. Training requires separate human approval after record-level audits.

## Conclusions

- **Explicit classes exist only in TDC `PAMPA_NCATS`**: high (1) versus low-to-moderate (0) — the zero class is not pure “low” [TDC ADME card, PAMPA section](https://tdcommons.ai/single_pred_tasks/adme/#pampa-permeability-ncats).
- **PerMM publishes continuous coefficients, not low/high labels.** Binning would be a new, unapproved rule; calculated values/threshold must never be measured labels [PerMM, Database Content; Performance](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/).
- **General PAMPA is not BBB.** TDC describes PAMPA as non-cell-based, without active/efflux transporters, useful for absorption prediction [TDC ADME card](https://tdcommons.ai/single_pred_tasks/adme/#pampa-permeability-ncats). PerMM lists BBB as a separate system from PAMPA/BLM/Caco-2/MDCK [PerMM Abstract; Database Content](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/).
- **Recommendation: defer both.** PAMPA_NCATS is nearer as a named-assay proxy, but cutoff, membrane/pH, class counts, rights, and overlaps are unresolved; PerMM first needs narrowing to measured records from one system.

## PAMPA_NCATS (TDC / NCATS)

- **Denominators:** 2,035 NCATS compounds; separate 142 marketed/approved drugs via `get_approved_set()` [TDC ADME card](https://tdcommons.ai/single_pred_tasks/adme/#pampa-permeability-ncats). Siramshetty et al. (2021) describe updating QSAR models on NCATS Tier I data and validating on marketed drugs [PubMed 34176369, Abstract](https://pubmed.ncbi.nlm.nih.gov/34176369/); [DOI](https://doi.org/10.1177/24725552211017520).
- **Endpoint/matrix:** binary prediction of high vs low-to-moderate permeability in a noncellular artificial-membrane (PAMPA) assay from SMILES [TDC ADME card](https://tdcommons.ai/single_pred_tasks/adme/#pampa-permeability-ncats). No BBB, cell, transporter, species, or in-vivo matrix is the endpoint.
- **Measurement vs prediction:** [Kato et al., section 3.2](https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/) identify the Siramshetty Tier I endpoint as gastrointestinal PAMPA at pH 7.4. [AID 1508612](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1508612/description/JSON) describes a gastrointestinal membrane protocol at this pH. Neither establishes the exact TDC file lineage, class cutoff, replicate handling or per-class counts. The [NCATS PAMPA-BBB screen](transport_feasibility.md) is a different assay.
- **Splits:** generic random/scaffold `get_split()` (default 70/10/20) [TDC Data Splits](https://tdcommons.ai/functions/data_split/). `PAMPA_NCATS` is absent from the ADMET benchmark group's table, so no fixed benchmark split is published there [ADMET Group overview](https://tdcommons.ai/benchmark/admet_group/overview/); any TDC split proves nothing about independence from project B3DB structures.
- **Overlap:** identity overlap between the 2,035 and 142 sets, and with B3DB/PerMM compounds or originating studies, is not reported in the aggregate metadata above and was not measured here (no record queries).
- **Terms:** the card shows “Not Specified” beside a CC BY 4.0 link [TDC ADME card](https://tdcommons.ai/single_pred_tasks/adme/#pampa-permeability-ncats) — ambiguous scope; upstream NCATS/data rights and exact file version still require confirmation before any acquisition.

## PerMM

- **Denominators (mixed units):** 506 molecules; 132 bilayer experimental points plus 1,808 PAMPA/BBB/Caco-2/MDCK points (Avdeef compilations) [PerMM, Database Content](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/). Same compound may appear in several systems. Performance subsets (PAMPA-DS 280, BBB 182, Caco-2/MDCK 165) are evaluation subsets, not per-system totals [PerMM, Performance](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/).
- **Endpoints:** PerMM reports calculated pH-dependent `log Pm−7.4` and intrinsic `log P0` for BLM and PAMPA-DS. For BBB and Caco-2/MDCK only calculated `log P0` is reported. The calculation settings (pH 7.4, 298 K) do not establish the conditions of the compiled experiments [PerMM, Database Content; User-Defined Options](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/).
- **Measurement vs prediction:** the database deliberately separates experimentally measured coefficients (literature bilayers; Avdeef compilations) from PerMM-calculated coefficients [PerMM, Introduction; Database Content](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/). Its only threshold-like rule — calculated `log P0 BBB > −4.35` suggesting BBB-permeable if not an efflux substrate — applies to **calculated** values [PerMM, Performance](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/).
- **Splits/overlap:** no train/validation/test split is published; transport annotations come from HMDB/DrugBank/Metrabase [PerMM, Database Content](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/). Compound/study overlap with PAMPA_NCATS or this project is unmeasured here.
- **Terms:** the paper states free web access [PerMM, Abstract](https://pmc.ncbi.nlm.nih.gov/articles/PMC6781619/), which is not by itself a data-reuse/redistribution licence for third-party compiled measurements; release, export fields, and upstream rights remain to be confirmed with the maintainer before acquisition.

## Decision needed before any next step

Human approval must specify: endpoint name (general PAMPA proxy vs a PerMM measured system), original cutoff/bins if any, membrane/pH/units, exact source version and licence, identity/study decontamination against the frozen project cohort, and minimum per-class/per-system support. Until then: **no acquisition, training, or BBB claim from either source.**
