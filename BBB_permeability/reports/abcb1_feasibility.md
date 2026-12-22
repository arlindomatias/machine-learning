# Metrabase supplements lack ABCB1 assay provenance

**2026-12-21 · Phase 6 · Documentation-only review accepted**

Later archival discovery extends this initial review's release evidence.
An archived 2023 download listing advertises Metrabase v1.1.
Its payload and changes remain unverified.
See the accepted [provenance search](abcb1_provenance_search.md).

Both Metrabase v1.0 supplements remain reachable through tested routes.
Published descriptions report substrate and tested non-substrate records.
ABCB1-specific CSV contents were not verified through record inspection.
Their six-column schema lacks assay context and study references.
Supplement processing ignored stereochemical distinctions.
These files alone cannot establish the required assay provenance.
The full database was inaccessible through the tested routes.
Copies elsewhere remain possible.
Inspection covered headers, without acquiring records or assay outcomes.
Record counts and unique-compound counts were not measured.
Independent review confirmed published counts and documented access limitations.
It retained unresolved rights caveats and relied on transcribed headers.
The orchestrator accepted this documentary review after wording corrections.
The user must choose deferral or scoped primary-provenance recovery.
Future identity-only processing must first mask `action_type`.
Counts by `action_type` expose outcomes and require separate approval.
Holdout protection remains mandatory before any expanded outcome access.
Feasibility minima, eligibility thresholds and new labels remain unapproved.

## Reachability is limited to tested routes

The [Metrabase paper](https://link.springer.com/article/10.1186/s13321-015-0083-5) describes **v1.0** (23 June 2015, *J Cheminform* 7:31) as freely available under **CC BY-SA 4.0** and documents a Download section with a MySQL dump, schema, user manual and MBTPsubDS files ([Availability and requirements](https://link.springer.com/article/10.1186/s13321-015-0083-5)). On 2026-12-21 the legacy portal `https://www-metrabase.ch.cam.ac.uk/` returned HTTP 200 with a **66-byte** body reading "Metrabase has been retired", `Last-Modified: Tue, 23 Jul 2024 06:41:48 GMT`; `/metrabaseui/`, `/download` and `/Download` returned HTTP 404 (local header-only inspection, 2026-12-21). Those observations cover the routes tested, not global availability: web search was unavailable (HTTP 402), the Wayback CDX API was temporarily offline, and no archived dump, schema, entity-relationship diagram or manual was located. An official mirror or institutional repository cannot be excluded from this review.

The publisher supplements are live: [Additional file 1](https://static-content.springer.com/esm/art%3A10.1186%2Fs13321-015-0083-5/MediaObjects/13321_2015_83_MOESM1_ESM.csv) (`MOESM1_ESM.csv`) and [Additional file 2](https://static-content.springer.com/esm/art%3A10.1186%2Fs13321-015-0083-5/MediaObjects/13321_2015_83_MOESM2_ESM.csv) (`MOESM2_ESM.csv`) returned HTTP 200 to `HEAD`, with `Content-Length` 366,485 and 368,305 bytes, `Last-Modified: Mon, 09 Apr 2018 19:16:19 GMT` and `x-goog-hash` CRC32C/MD5 headers (local header-only inspection, 2026-12-21). The six-column header lines were read by a separate byte-range request, distinct from the `HEAD` checks; no content hash was calculated or validated during this review. The [PMC Additional files](https://pmc.ncbi.nlm.nih.gov/articles/PMC4477067/) labels (357.9 and 359.7 KB) match those byte counts, and the paper reports 2,901 and 2,913 records for MBTPsubDS1_0 and MBTPsubDS1_0a ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). Here **v1.0** identifies the release described in the 2015 paper; the 2018 `Last-Modified` value is observed hosting metadata, not release identity or a verified snapshot, and no later release is documented in the article or reachable from the portal, where further curation, non-human species and completed activity metadata were described as planned for subsequent releases ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). Byte identity with what the portal previously served is unverified. ChEMBL and ISTransbase records were not consulted. Per the researcher report, no supplement data rows were acquired or inspected and no ABCB1-specific CSV content or counts were verified; the only ABCB1 counts cited are published Table 1 source totals.

## Licence scope and upstream terms remain unresolved

The paper's [Rights and permissions](https://link.springer.com/article/10.1186/s13321-015-0083-5) section states **CC BY 4.0** for the article and a **CC0** waiver for "the data made available in this article, unless otherwise stated". Separately, [Availability and requirements](https://link.springer.com/article/10.1186/s13321-015-0083-5) states **CC BY-SA 4.0** for Metrabase v1.0 while saying integrated data "retains the licensing of the original data sources" and that `datasource id` and `datasource version` identify each record's source. The paper also says the authors of TP-Search, Human Protein Atlas and ChEMBL gave permission to distribute their data "as part of Metrabase" ([Acknowledgements](https://link.springer.com/article/10.1186/s13321-015-0083-5)) and that 1,009 records came from Sedykh et al. and Poongavanam et al. ([Activities](https://link.springer.com/article/10.1186/s13321-015-0083-5)).

The supplement header contains only `cmpd_id,gene_symbol,action_type,cmpd_name,smiles,protein_symbol` (local header-only inspection, 2026-12-21). With no datasource or reference column, the upstream carve-out cannot be applied row by row, and permission to distribute data as part of Metrabase does not by itself establish terms for a re-extracted project subset. This note makes no legal determination: whether the publisher treats the CSVs as article data under CC0 or as database content under CC BY-SA 4.0 is unresolved, TP-Search and ChEMBL v12/v14 licence texts were not retrieved, and rights for the Poongavanam and Sedykh compilations are not addressed beyond citation. Rights for the supplements therefore remain unresolved; reuse or redistribution requires clarification and explicit approval, and project approval does not itself grant or determine a licence.

## Six columns omit assay context and ignore stereochemical distinctions

The CSV schema exposes an internal compound ID, gene and protein symbols, an action type, a compound name and a SMILES string. The paper identifies five key relational activity fields—`cmpd_id`, `protein_id`, `action_type`, `ref_id` and `species`—and states that other activity fields, including assay descriptions, measurements, cell lines and concentrations, "may have only been partially completed in this release" ([Activities](https://link.springer.com/article/10.1186/s13321-015-0083-5)). Even in the full database, `species` denotes the organism of the protein, v1.0 holds only human-related records, and separate cell-line coverage for substrate records is an aim rather than a verified per-transporter count ([Construction and content](https://link.springer.com/article/10.1186/s13321-015-0083-5); [Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). The CSV schema has no field documenting uptake, efflux, monolayer, vesicle or cell-accumulation assay type, controls, concentration, Km or transport direction.

The supplement processing did not preserve stereochemical distinctions; the limitation is in that processing, not in SMILES representation. The database stored MDL molfiles, absolute SMILES, standard InChI/InChIKey and a `cmpd_variants` table for stereoisomers and multi-component structures ([Compounds](https://link.springer.com/article/10.1186/s13321-015-0083-5)). The published supplements state that "stereoisomers were not considered", that multi-component structures were replaced by single-component counterparts, and that duplicates from ignored stereoisomerism and salts were removed ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). SMILES strings may still encode stereochemistry, but the tested form cannot be confirmed and matching cannot be assumed to be isomeric; identity must be re-derived from the `smiles` column because no InChI, InChIKey or molfile is supplied. The authors also warn that stereoisomers can have substantially different bioactivities (same section).

The action vocabulary separates protein-activity labels (substrate, non-substrate) from compound-activity labels (inhibitor/repressor, stimulator/inducer) ([Table 2](https://link.springer.com/article/10.1186/s13321-015-0083-5/tables/2)), and the paper flags threshold ambiguity for inhibitor calls ([Activities](https://link.springer.com/article/10.1186/s13321-015-0083-5)). Both supplements contain only unique substrate and non-substrate records; modulator and inhibition actions are excluded from the CSVs even though they appear in Table 1 ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)).

## Published counts are not ABCB1 support or BBB labels

[Table 1](https://link.springer.com/article/10.1186/s13321-015-0083-5/tables/1) reports 566 substrate and 469 non-substrate ABCB1 compounds, alongside 311 −Mod, 113 nInh, 43 +Mod and 18 nInd entries, with the footnote that figures count included compounds "for their corresponding actions". Those action-level cells may overlap and are not supplement row counts or unique compounds; the 2,901/2,913 supplement interactions have no published ABCB1 breakdown. The sum **566 + 469 = 1,035** is the sum of published cells and an upper bound on the unique union; overlap for ABCB1 was not measured. The paper's conflict-removal policy removes conflicting substrate/non-substrate pairs from file 1 and restores some in file 2 ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). The paper's [Figure 1](https://link.springer.com/article/10.1186/s13321-015-0083-5) reports source contributions for the entire database, not an ABCB1-specific fraction, and was not digitised.

The supplements also filtered out mixtures, coordination complexes, metal-containing, inorganic, polymer and metalloid compounds, and molecules above 1 kDa, and file 1 removed all conflicting substrate/non-substrate pairs while file 2 restored some using a publication-count rule that is not a quality criterion ([Utility and discussion](https://link.springer.com/article/10.1186/s13321-015-0083-5)). Curation used supervised undergraduate curators and two/three-curator verification ([Construction and content](https://link.springer.com/article/10.1186/s13321-015-0083-5)). The paper documents integration of TP-Search, ChEMBL and other published records; actual overlap of these supplements with ChEMBL and ISTransbase was not measured.

A Metrabase substrate call represents a functional interaction label.
Assays contributing these labels are heterogeneous.
The paper defines substrates through transport and non-substrates through testing.
See [Activities](https://link.springer.com/article/10.1186/s13321-015-0083-5).
The CSV schema lacks direction, tissue, barrier and BBB-localisation fields.
This observation does not establish their absence throughout the database.
Substrate and inhibitor labels remain independent.
Atorvastatin illustrates both roles in the published example.
See [Use case 1](https://link.springer.com/article/10.1186/s13321-015-0083-5).
Recorded non-substrate status does not establish assay-specific non-transport here.
Concentrations, systems and controls cannot be assessed from these columns.
Efflux may limit exposure without demonstrating brain entry.
Inhibition remains separate from substrate transport.
See [transport feasibility](transport_feasibility.md), "Distinguishing the questions".
ABCB1 substrate status remains a candidate functional proxy.
It does not establish BBB permeability or directional efflux.
BBB-relevant record counts and fractions remain unknown.

## Decision requires deferral or separately scoped provenance recovery

The supplements cannot supply the species, assay system, controls, direction, primary reference or study independence needed to evaluate the transporter endpoint, and the datasource fields needed to resolve upstream rights were dropped. Because cheap descriptive counts of the public files still cannot recover that provenance, they are not a sufficient basis for an ABCB1 endpoint, and a row count by `action_type` would also expose outcomes: the published Table 1 counts do not authorize inspecting supplement outcomes. An initial draft proposing pilot counts of supplement rows by `action_type` is withdrawn because `action_type` is an outcome field; the current scope is documentation only. Any future **identity-only** step must mask `action_type` before reading rows and must not produce counts by action type before separate authorization and holdout protection; even such a step would need its own approved scope, frozen file hash and masked-outcome handling. Identical constraints apply to checking overlap with development or holdout identities.

Two options therefore remain for the user: **defer ABCB1** as a modelling target, consistent with the Phase 1 recommendation to defer Metrabase pending rights and assay-context review ([source audit](source_audit.md)), or **separately scope recovery of primary provenance**—an archived or otherwise held copy of the v1.0 relational data, or upstream ChEMBL/ISTransbase/publication records—with version, rights and assay metadata verified before acquisition. Both options await a user decision; the second is new research outside this review and would need explicit authorization, file hashes and approval of any provenance fields or eligibility rules before data access. No new compound acquisition, supplement data-row inspection, record-level access, outcome inspection, new labels, thresholds or fits were performed or approved here.

## Conclusion

Metrabase v1.0 is a retired source whose reachable artefacts are publisher supplements derived from the published v1.0 release, with 2018 `Last-Modified` hosting metadata and no verified byte snapshot. The missing assay context and ignored stereochemical distinctions are design properties of those files, not gaps recoverable by counting them, and the supplement licence scope and upstream terms remain unresolved. Until the user chooses deferral or a separately authorized primary-provenance recovery, ABCB1 remains an unmeasured candidate with unresolved evidence and rights.
