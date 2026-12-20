# AID 1845228 — public-use terms and attribution

**Phase 6 · 2026-12-20 · Policy and source metadata only.** No substance (SID),
compound (CID) or result records were retrieved for this note. Statements below
are transcribed from owner pages checked on 2026-12-20; this is not legal advice
and it approves no acquisition.

## Source facts

- **Assay:** PubChem BioAssay **AID 1845228**, version 1, revision 2, "NCATS
  Parallel Artificial Membrane Permeability Assay (PAMPA) - Blood-Brain Barrier
  (BBB) Permeability Screen" ([description JSON](https://pubchem.ncbi.nlm.nih.gov/rest/pug/assay/aid/1845228/description/JSON)).
- **Depositor:** `NCGC` (NCATS), source ID `ADME-PAMPA-BBB-Shah`, last data change
  2024-01-17, submitter Pranav Shah (NCATS, Rockville MD). The record carries a
  data-quality disclaimer from the submitter.
- **Linked paper:** Kato R, Zeng W, Siramshetty VB, Williams J, Kabir M, Hagen N,
  Padilha EC, Wang AQ, Mathé EA, Xu X, Shah P. *Development and validation of
  PAMPA-BBB QSAR model to predict brain penetration potential of novel drug
  candidates.* Front Pharmacol 2023;14:1291246.
  [DOI](https://doi.org/10.3389/fphar.2023.1291246) ·
  [PMID 38108064](https://pubmed.ncbi.nlm.nih.gov/38108064/) ·
  [PMC10722238](https://pmc.ncbi.nlm.nih.gov/articles/PMC10722238/). Its data
  availability statement names this AID.
- **Aggregate public counts (metadata only):** 438 SIDs, 437 CIDs — one more SID
  than CID; cause unresolved.

## Terms as published

**Host (NCBI/NLM).** [NCBI policies](https://www.ncbi.nlm.nih.gov/home/about/policies/)
state that information created by or for the US government is in the public
domain in the United States and may be freely distributed and copied, with
acknowledgement requested; NCBI "places no restrictions on the use or
distribution" of molecular data and does not accept submissions whose
submitters request reuse restrictions. The same page warns that submitters may
still claim copyright or other IP rights, that NCBI cannot assess such claims,
and that NCBI has no rights to transfer. [NLM web policies](https://www.nlm.nih.gov/web_policies.html)
repeat the public-domain rule, request the credit "Source: National Library of
Medicine", and reserve copyright for contributed/licensed material.

**PubChem distribution.** [Downloading PubChem data](https://pubchem.ncbi.nlm.nih.gov/pcfe/docs/markdown/downloads.md)
describes PubChem as "free to use" with most data downloadable, notes exceptions
where contributor licensing prevents bulk downloads, states that a source may
provide explicit license information, and directs users to the data source for
current licensing. [Programmatic access](https://pubchem.ncbi.nlm.nih.gov/pcfe/docs/markdown/programmatic-access.md)
adds a usage policy of at most five requests per second and a 30 s request
timeout, with no API keys or whitelists.

**Article.** The paper is **CC BY 4.0**: use, distribution and reproduction are
permitted with credit to the authors and the original publication, and no
implied endorsement.

**Contributor (NCGC).** **Not verified.** The PubChem source page
([pubchem.ncbi.nlm.nih.gov/source/NCGC](https://pubchem.ncbi.nlm.nih.gov/source/NCGC))
returned a browser/reCAPTCHA challenge from this environment, and the assay
description JSON contains no license field. The NCATS ADME portal
([opendata.ncats.nih.gov/adme](https://opendata.ncats.nih.gov/adme/)) is a
JavaScript application whose served HTML carries no terms or license text, and
no NCATS-wide data-reuse statement was located.

## Local analysis vs redistribution

| Use | Assessment |
|---|---|
| Local retrieval via PUG-REST, identity matching, overlap/QC, raw responses kept under `$DATA` | Low risk: "free to use" plus federal public-domain status support internal research use. Record request date, query, and per-response SHA-256; keep out of Git. |
| Publishing code, aggregate counts, statistics, metadata, hashes | Low risk: no row-level content is reproduced. Cite the assay and the paper. |
| Committing or publishing row-level records, or a derived table that reconstructs them (SID/CID + permeability) | **Unresolved.** US copyright is unlikely to bar reuse of federally produced NCATS data, but the NCGC source-page license is unchecked, some compounds come from more than 60 projects that may include collaborator material, and non-US database rights are not addressed by US public-domain reasoning. Hold until the source license is read. |
| Reproducing figures/tables from the paper | Permitted under CC BY 4.0 with attribution. |

The TDC `PAMPA_NCATS` card's "Not Specified" beside a CC BY 4.0 link is not
evidence about these upstream terms.

## Attribution

Minimum for any output that uses the assay (adapt wording as needed):

> Assay data: NCATS PAMPA-BBB screen, PubChem BioAssay AID 1845228
> (https://pubchem.ncbi.nlm.nih.gov/bioassay/1845228). Source: National Library
> of Medicine.

Add the Kato et al. (2023) citation — required when using paper content, good
practice otherwise — and a non-endorsement note: neither NLM/NCBI nor NCATS
endorses this work. NLM's [logo policy](https://www.nlm.nih.gov/web_policies.html)
forbids using NLM/NIH logos in non-federal products.

## Uncertainties and open checks

1. NCGC contributor license unverified (bot challenge). Check the source page in
   a browser and record date, text, and URL.
2. Whether all 438 SIDs are NCATS-internal or include collaborator compounds.
3. Database rights outside the United States.
4. The record is mutable (version 1 / revision 2); any future snapshot needs its
   date and response hashes.
5. Whether a derived table would count as the "bulk download" some contributor
   agreements restrict — unknown.
6. TDC's general PAMPA files are a different resource and are outside this audit.

The user [authorized](decisions.md) a local research audit. The public
download and NCBI policies support that limited use. This does not resolve
contributor-specific rights. Keep the CSV, structures and record-level
links local. Public materials are limited to citations, code, hashes and
aggregate audit counts. Do not redistribute individual records without
clarification.
