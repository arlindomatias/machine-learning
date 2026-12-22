# Metrabase v1.0 schema verified; primary methods remain inaccessible

**2026-12-21 UTC · Phase 6 · Three authorized works**

**Status: independently reviewed; documentary pass accepted and closed.**

The archived manual identifies its edition as **v2015.02**. It contains a diagram titled **Metrabase 1.0 schema**. It documents activity and source identifiers. No crosswalk to either cited paper was verified. Neither paper yielded an accessible methods section.

## Evidence

| Work and locator | Verified evidence | Limits and rights |
|---|---|---|
| [Metrabase manual, Wayback capture `20240331045946`](https://web.archive.org/web/20240331045946id_/https://www-metrabase.ch.cam.ac.uk/static/metrabaseui/downloads/MetrabaseManual.pdf), pp. 1–2, 6–8, 13, 25–26 | The cover gives the edition. The contents list activities, proteins, compounds and data sources. Page 6 labels the v1.0 schema. Cropped OCR recovered `activities`, `refs`, `compounds`, `proteins` and `datasources`. Section 2.1 lists `cmpd_id`, `protein_id`, `ref_id`, `action_type` and `species`. It says every v1.0 record has `species = human`. It also documents `published_label` and warns that cell systems, concentrations and other assay details may be incomplete. Section 2.4 identifies `datasource_id` and `datasource_version` as source fields where applicable. | The human value does not establish the assay host. The checked definitions do not establish controls or direction. No import mapping to either paper was found. Page 25 states CC BY-SA 4.0 for Metrabase and retains upstream terms. Page 26 carries a Cambridge copyright notice and reserves rights. Standalone manual reuse and upstream record reuse remain unresolved. |
| [Szakács et al.](https://doi.org/10.1016/j.ccr.2004.06.026), PMID `15324696`, *Cancer Cell* 6:129–137 | Bibliographic identifiers confirmed. The DOI led to an Elsevier intermediary. The public PDF and ScienceDirect routes returned 403. The indexed CiteSeerX route redirected to a Wayback response with 429. | No methods section was inspected. Target species, assay host, controls, concentration design and transport direction remain unverified from the primary paper. No reuse licence was verified. |
| [Chen et al.](https://doi.org/10.1021/mp100465q), PMID `21413792`, *Molecular Pharmaceutics* 8:889–900 | Bibliographic identifiers confirmed. The publisher route returned 403. Europe PMC and OpenAlex supplied no open methods route. | No methods section was inspected. Target species, assay host, controls, concentration design and transport direction remain unverified from the primary paper. No reuse licence was verified. |

The manual also limits the usefulness of `published_label`.
It was unpopulated for records linked to external databases.
Schema documentation does not establish record availability or field completeness.
It does not establish ABCB1 endpoint eligibility.

The [accepted sourcing report](abcb1_provenance_search.md) describes Szakács as an expression–cytotoxicity proxy. It describes the Chen branch as inhibitor classification based on a resistance readout. Those descriptions were not independently confirmed in primary methods here. Neither establishes direct, directional transport. The manual's fields could support a crosswalk, but their definitions do not establish which studies were imported.

## Access and checks

Times below are UTC on 2026-12-21. The manual returned HTTP 200 with `application/pdf` at **22:07:31**. It has 26 pages and no PDF bookmarks. Embedded creation and modification timestamps both read `2015-07-07T20:41:43Z`. These are file timestamps, not a release date. The PDF SHA-256 is `b2633553a82698b0779e426a3336bc6be27e468839283ab9bd6f2c08d07f5a09`. Its SHA-1 in Base32 matches the previously recorded Wayback digest, `HHMFXCCL55DGMPDYCKOAWIRSHTPSYDIL`.

| Other temporary response | Time and result | SHA-256 |
|---|---|---|
| [Standard Wayback replay](https://web.archive.org/web/20240331045946/https://www-metrabase.ch.cam.ac.uk/static/metrabaseui/downloads/MetrabaseManual.pdf) | 22:07:15 · 503 | `e084d527921708642a79724e9f0210da659bbc0905c6ce9a3a1f416e4628091c` |
| [Szakács DOI destination](https://linkinghub.elsevier.com/retrieve/pii/S1535610804002065) | 22:07:15 · 200, intermediary | `7338049ad2bbf8144a5d6653087d4b887cf7815a9505706b2086d860616a0f10` |
| [Szakács publisher PDF route](https://www.cell.com/article/S1535610804002065/pdf) | 22:07:31 · 403 | `d2e14106624872bdf51efe6a74efd2ca69810920cc69849eb2669848eace2372` |
| [Szakács ScienceDirect](https://www.sciencedirect.com/science/article/pii/S1535610804002065) | 22:07:49 · 403 | `2e844b82de1888ac36e4d0cd1686994e2f9590d7bfa4f5f337ccf11270869aba` |
| [Szakács CiteSeerX listing](https://citeseerx.ist.psu.edu/viewdoc/summary?doi=10.1.1.218.3313) | 22:08:06 · 429 after redirect | `acddeea87621c8de1906f0dd0ada23a9e688ae5fdbc4a340308177072edff1bc` |
| [Chen publisher route](https://pubs.acs.org/doi/10.1021/mp100465q) | 22:07:15 · 403 | `a932977f91e6363013c7be50cd7939ea0b2a94535dbcc8e7d7d85475b162a27f` |
| [Europe PMC metadata for both PMIDs](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID%3A15324696%20OR%20EXT_ID%3A21413792&resultType=core&format=json) | 22:07:15 · 200 | `c37c84c71e97d3c440081f5c663bef49282c6a8732feecb339ba58d71665d5a8` |
| [OpenAlex Chen locations](https://api.openalex.org/works/https://doi.org/10.1021/mp100465q?select=doi,open_access,locations) | 22:07:31 · 200 | `02dc5643b48da6ee561fcd97242b70d225cbb3e390dce4899aa667ab63b833f9` |
| [OpenAlex Szakács locations](https://api.openalex.org/works/https://doi.org/10.1016/j.ccr.2004.06.026?select=doi,open_access,locations) | 22:07:49 · 200 | `abb500ec97b6b9c401550c3e2910c003575cf959c4b8e0a616dd61a0c05feb0a` |

Checked the manual's contents before selecting page regions. Output was restricted to definitions, rights text and allowed schema identifiers. Diagram labels were checked with two OCR modes. The text layer contained neither paper's DOI, PMID or author surname variants checked. This search cannot exclude unindexed text in images. HTML was parsed locally for methods headings before displaying content. No article body passages were displayed. No supplements, dumps, example records, assay outcomes or holdout data were inspected. No contacts were made. All ten SHA-256 values were checked against the responses. The temporary files were deleted.

## Recommendation

**Close this bounded pass.** Use the manual as schema documentation. Defer further relational recovery until a versioned source crosswalk appears. Revisit the two methods only if lawful copies become available. Require a documented citation-to-import link before attributing either protocol to Metrabase.

## Independent review

GPT-6.2 Sol reviewed the evidence with medium effort.
The archived manual returned HTTP 200 during independent retrieval.
Both manual digests, page count and internal dates matched.
The reviewer confirmed edition, schema identifiers, definitions and rights.
The reviewer also confirmed the `published_label` limitation above.
Primary-paper identifiers and pagination matched Europe PMC metadata.
OpenAlex supplied no open-text route for Chen.
Szakács metadata pointed to the previously blocked PDF.
The reviewer did not repeat blocked publisher requests.
Historical response statuses and nine non-manual hashes remain researcher-reported.
Only the manual checksum was independently reproduced.
Temporary review files were removed.

The orchestrator accepted this corrected documentary pass.
The user subsequently approved ABCB1 modelling deferral on 2026-12-21.
See [decisions](decisions.md) for the approved scope.
