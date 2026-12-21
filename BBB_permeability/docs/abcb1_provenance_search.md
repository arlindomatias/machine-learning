# ABCB1 provenance: Metrabase manual located in the archive

**Access date: 2026-12-21 UTC. Phase 6 documentary search.**

**Status: independent review completed; documentary findings accepted.**

Wayback preserved Cambridge's Metrabase download listings. The listings name the v1.0 MySQL dump. Wayback also indexed the manual, and its replay answered a header request. No separate schema or accessible dump was verified. The 2023 listing advertises v1.1 and retains a v1.0 link. This updates the historical release picture in [the feasibility review](abcb1_feasibility.md).

## Verified evidence

| Source and locator | Evidence and limits |
|---|---|
| [Mak et al., 2015](https://doi.org/10.1186/s13321-015-0083-5), **Activities**, **Availability and requirements**, references 1, 9, 24 and 31 | The paper describes the dump, schema and manual. It documents `ref_id`, `species`, datasource ID and datasource version. The activity-field passage does not explicitly define `species` semantics. Assay descriptions, cell lines and concentrations may be incomplete. It names direct TP-Search and ChEMBL v12/v14 imports. It also names Sedykh and Poongavanam compilations. Metrabase v1.0 retains upstream terms alongside CC BY-SA 4.0. |
| [Cambridge Download, 2017-04-22](https://web.archive.org/web/20170422150633id_/http://www-metrabase.ch.cam.ac.uk:80/download.html), **Metrabase**, **User manual** and footer | The v1.0 link is `/downloads/metrabase1_0.tar.gz`. The page identifies `metrabase1_0.sql` as the dump file. The manual link is `/downloads/MetrabaseManual.pdf`. The footer states CC BY-SA 4.0 for Metrabase. There is no separate schema link on this page. |
| [Cambridge Download, 2023-03-22](https://web.archive.org/web/20230322185941id_/https://www-metrabase.ch.cam.ac.uk/metrabaseui/pageview/download/), **Download** and footer | The main dump link names v1.1. A separate v1.0 link points to `/static/metrabaseui/downloads/metrabase1_0.tar.gz`. The manual moved to the same directory. The page states CC BY-SA 4.0 for Metrabase. Capture dates do not establish release dates. The v1.1 changes and payload remain unverified. |
| [Wayback manual replay, 2024-03-31](https://web.archive.org/web/20240331045946/https://www-metrabase.ch.cam.ac.uk/static/metrabaseui/downloads/MetrabaseManual.pdf), capture `20240331045946` | CDX lists HTTP 200, `application/pdf` and digest `HHMFXCCL55DGMPDYCKOAWIRSHTPSYDIL`. Replay `HEAD` returned 200 and `application/pdf`. The [live path](https://www-metrabase.ch.cam.ac.uk/static/metrabaseui/downloads/MetrabaseManual.pdf) returned 404 to `HEAD`. The manual body, edition and standalone reuse terms remain unverified. |
| [Cambridge Apollo catalogue](https://api.repository.cam.ac.uk/server/api/discover/search/objects?query=Metrabase), query `Metrabase`, `searchResult.page` | Two hits: `1810/256825` and `1810/278798`. Their listings identify other research. Neither is a listing for the database, schema or manual. This single catalogue query cannot exclude a deposit. |
| [Sedykh et al., 2013](https://doi.org/10.1007/s11095-012-0935-x), PMID `23269503`, **Experimental data curation**, **Transporter data sets**, and **Results and Discussion**, paragraph identifying the collection's sources | HITDB combined public observations into harmonized records and assigned confidence scores. Historical material came from TP-Search. Later reports came from ChEMBL and individual publications. The main methods do not supply linked ABCB1 protocols. The paper points to Supplementary Methods. The [PMC supplement listing](https://pmc.ncbi.nlm.nih.gov/articles/PMC3596480/#S19) lists a Word document and spreadsheets. Access to the manuscript does not establish reuse rights for the compilation. |
| [Poongavanam et al., 2012](https://doi.org/10.1016/j.bmc.2012.03.045), PMID `22595422`, **§4.1**, **§2.1** external-set sourcing paragraph, references 25–27 | The substrate compilation combines literature calls with an NCI60 expression–cytotoxicity proxy from Szakács. The inhibitor compilation includes Chen's murine P388 multidrug-resistance data and Broccatelli's literature, ChEMBL and WOMBAT material. TP-Search appears in a separate external substrate set. Which branches Metrabase imported remains unknown. The paper states CC BY-NC-ND 3.0. That notice does not resolve rights to reuse source records. |
| [Ozawa et al., 2004](https://doi.org/10.1023/B:PHAM.0000048207.11160.d0), PMID `15587938`, bibliographic record; Sedykh, reference 7 | The letter identifies TP-Search as a pharmacokinetics database. Sedykh identifies its historical host as `www.tp-search.jp`. Bibliographic records establish the citation. The imported version, underlying study identifiers, protocol fields and database terms remain unverified. |
| [ChEMBL 12 README](https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_12/README) and [release notes](https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_12/chembl_12_release_notes.txt), **ASSAYS** additions | The release notes document `ASSAY_ORGANISM`, `ASSAY_TAX_ID` and `ASSAY_STRAIN`. Assay host and target organism can differ. The README states CC BY-SA 3.0 Unported, with resource URL and release attribution. |
| [ChEMBL 14 README](https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_14/README), [LICENSE](https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_14/LICENSE) and [release notes](https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/chembl_14/chembl_14_release_notes.txt), assay-description edits | The README and licence identify CC BY-SA 3.0 Unported. The notes document edits to assay descriptions. The release is identifiable, but its ABCB1 assay fields and the Metrabase crosswalk were not verified. |

## Experimental metadata recoverable from the documents

- Poongavanam §4.1 describes NCI60 tumour cell lines. It correlates transporter mRNA with cytotoxicity across the panel. That design does not measure directional transport. The paper also describes a separate murine inhibitor source. Resistance in P388 cells is a different readout.
- Sedykh's harmonization combines evidence from multiple public sources. The general uptake and efflux framing does not specify assay direction per observation. Neither compilation establishes a uniform direct transport assay for the imported subset.
- The documents distinguish target organism from assay host. They do not establish ABCB1 control arms, concentration designs or directional flux for specific imported observations. No apical-to-basolateral, reverse, or BBB compartment assignment was verified for those observations.
- Source lineage can repeat. Sedykh draws from both database families imported directly by Metrabase. Poongavanam documents ChEMBL and TP-Search in different branches. These citation paths do not establish duplicated experiments or independent studies.

## Checks and limits

- **Ten documentary units checked:** the ten evidence-table rows. Nine were consulted through text or listings. The manual was checked through metadata only. ChEMBL releases count separately; mirrors count with their source. Archive services are access channels, not additional documentary units. Proposed follow-up references received bibliographic checks only.
- **Two archive services:** [Wayback CDX host index](https://web.archive.org/cdx/search/cdx?url=www-metrabase.ch.cam.ac.uk%2F*&output=json&filter=mimetype:text%2Fhtml&filter=statuscode:200&collapse=urlkey&limit=30) and [Arquivo.pt version history](https://arquivo.pt/textsearch?versionHistory=www-metrabase.ch.cam.ac.uk%2F&maxItems=10). Arquivo.pt listed homepage captures. It had no hits for `/metrabaseui/` or either Download page.
- **Nine checks returned no relevant match:** three Arquivo.pt paths, one Apollo query and five CDX queries. The CDX misses covered the older manual path, three listed dump paths and a `schema|erd` URL filter. Dump checks used index metadata only. These misses cannot exclude unindexed copies or schemas bundled inside other files.
- **Eleven failed or unproductive route attempts:** two web searches returned 402. Initial Europe PMC and Apollo API paths returned 404. The first Springer reference extraction and Apollo frontend extraction yielded no usable results. ChEMBL 12 `LICENSE` failed twice and its `README` failed once before succeeding. The raw Wayback manual `HEAD` returned 503; standard replay succeeded. The live manual `HEAD` returned 404.
- Checked paper identifiers against bibliographic metadata. Compared both archival listings and checked manual headers. Read targeted methods and sourcing passages. No supplement rows, database dumps, individual outcomes, project holdout, or compound records were inspected. No authors were contacted.

## Recommendation for separate approval

**Go for one bounded documentation pass.** Start with the archived manual. Inspect contents, schema diagrams and field definitions only. Stop at worked examples or tables with compound records. Record edition and rights before retaining any copy.

Then check methods in at most two cited papers: [Szakács, reference 25](https://doi.org/10.1016/j.ccr.2004.06.026), and [Chen, reference 27](https://pubmed.ncbi.nlm.nih.gov/21413792/). These identifiers come from Poongavanam's references. Record target species, assay host, controls, concentration design and direction. Require a documented link before attributing protocols to Metrabase.

**No-go for broader relational recovery on present evidence.** Stop after the manual and those two methods checks. Reopen only if a versioned schema or documented source crosswalk surfaces. Any record acquisition needs separate approval and rights verification.

## Independent review and acceptance

The independent reviewer used GPT-6.2 Sol with medium effort.
Both archived listings and manual metadata were independently confirmed.
Source-lineage claims and ChEMBL release terms were also confirmed.
The reviewer confirmed the two proposed follow-up references.
Szakács: PMID `15324696`, DOI `10.1016/j.ccr.2004.06.026`.
Chen: PMID `21413792`, DOI `10.1021/mp100465q`.
The Apollo query reproduced the two unrelated catalogue hits.
Five targeted CDX queries reproduced empty results.
The general CDX index returned HTTP 503 during review.
Four Arquivo.pt routes timed out during independent checking.
Their earlier reported results were not independently reproduced.

HTML extraction incidentally displayed results and example passages.
The reviewer excluded these passages from the conclusions.
No PDF, supplement, dump or project holdout was opened.
No compound dataset was acquired or analyzed.
Future retrieval should restrict extraction before displaying document sections.

The orchestrator accepted these documentary findings after the corrections.
The proposed manual and methods pass still requires approval.
