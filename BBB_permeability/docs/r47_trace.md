# R47 — upstream bibliography trace (beyond Radchenko et al. 2020)

**Scope.** The initial bibliography screen was followed by authorized
structural tracing of the 55 development structures citing only R47.
No outcome extraction or test evaluation. Web access: 2026-12-20.

Of 55 structures, [53 matched exactly](../results/supplement_linkage.tsv).
Two matched only by InChI; their source metadata remain masked. The
[53 links](../results/supplement_sources.tsv) point to 15 supplementary
references. Eight carry a plasma label (references 101–103); 45 lack a
matrix label. These numbers refer to the supplement, not the B3DB R codes.
Neither matrix labels nor citations establish a comparable experiment.
[MLflow](http://127.0.0.1:5000/#/experiments/3/runs/76de94cfb2b842ae8c379d0435f9b28b).
Independent review reproduced both tables byte for byte. The two InChI-only
records had different isomeric graphs. A [restricted replay](http://127.0.0.1:5000/#/experiments/3/runs/708530e55c554b66a5fc61f2b0182f49)
added an automatic check of linkage counts against the local records and
reproduced the same tables.

## Record-level follow-up: primary paper identifiers

The [source screen](../data/r47_conditions.tsv) uses the supplement's
reference numbers. It records paper-level evidence from full texts for
98 and 100–103 and abstracts for the other ten papers. The five full texts
cover ten links (including a review); the ten abstracts cover 43 links.
This split by access level is distinct from the identifier check below:
reference 46 has a name match in an abstract, whereas 98 is a review.
Unknowns refer to the material checked. No publication was treated as
independent merely because its identifier differed.

On 2026-12-20 we found paper-level identifier leads for the eight plasma-tagged records
and two additional records with an empty tissue field. We compared the
local supplement names or compound numbers against the papers below.
The exact structural check ends at the supplement. A paper identifier
is a lead for tracing an experiment; it does not verify stereochemistry,
the chosen measurement or its transformation into a database value.
No numerical outcomes were extracted.

| Supplement reference | Exact links | Paper locator | What can be traced |
|---|---:|---|---|
| [46](https://europepmc.org/article/MED/15331914) | 1 | Abstract, named antihistamine panel | The supplement name occurs in a rat steady-state study with intravenous dosing and a brain/plasma comparison. The matrix is blank in the supplement. The abstract does not link the database entry to a specific sampling time. |
| [100](https://pmc.ncbi.nlm.nih.gov/articles/PMC3383382/) | 1 | Sections 2.3 and 3.1–3.2, Tables 1–2 | The study drug matches the supplement name. Rat brain and plasma were assayed after intravenous and oral dosing. The supplement matrix is blank. The experiment underlying the cited record remains unresolved. |
| [101](https://pmc.ncbi.nlm.nih.gov/articles/PMC4096303/) | 1 | Table 1, footnote a; experimental brain uptake methods | The same abbreviation occurs in a descriptor-based logBB calculation and a separate male CD1 mouse brain/plasma experiment at 5 minutes after oral dosing. The abbreviation alone cannot identify which result was used. |
| [102](https://pmc.ncbi.nlm.nih.gov/articles/PMC4102966/) | 4 | Table 2 and accompanying PET analysis | All four compound identifiers appear in the baboon PET table. It reports distribution volume and a brain/plasma AUC ratio over a 90-minute scan. Figure 3's 60-minute plasma display is a different summary. Neither establishes a single-time concentration ratio. |
| [103](https://pmc.ncbi.nlm.nih.gov/articles/PMC4032197/) | 3 | Table 3, footnote a | All three identifiers occur in the mouse pharmacokinetic table. Brain/plasma ratios use concentrations at 1 and 2 hours. Multiple administration routes appear, and some route-specific entries are missing. The supplement does not establish the route or aggregation rule. |

Thus even within the eight plasma-tagged links, the candidate measurements
span species, sampling windows and measurement types. Do not infer unbound
exposure from a plasma label, assign an unreported time, or count alternative
routes as independent corroboration of a database entry.

Of the other 43 links, **one has a secondary lead**. [Review 98](https://pmc.ncbi.nlm.nih.gov/articles/PMC3503343/)
names the compound, reports quantitative logBB and cites
[Verhoest et al.](https://doi.org/10.1021/jm900521k). The [primary abstract](https://pubmed.ncbi.nlm.nih.gov/19630403/)
uses a candidate code with different zero padding and does not establish
the underlying assay or which observation was selected.

For the remaining 42 links, 16 supplement names are empty (references 80
and 92). The other 26 include series numbers and aliases. This review
did not establish individual experimental sources for them. A missing
name or an unsuccessful literal abstract search does not rule out an
experiment in the full text or an earlier cited study.

## 1. Identity chain and precise locators

| Level | Source | Locator |
|---|---|---|
| B3DB token | R47 in the pinned B3DB files; mapped in `data/reference_catalog.tsv` to Radchenko et al. (2020), *Molecules* 25(24):5901, doi:10.3390/molecules25245901 | B3DB paper Table 1 row R47 (ref. 69); pinned `theochem/B3DB@75dab1cc607bb7a03f3de5c576cffd223e767844`, `data_curation/raw_data/raw_data_summary.tsv` NO. 47 (line 48); raw folder `data_curation/raw_data/R47/data_formatted_done.xls` (108,544 bytes, git blob `b0f6328c1d8e3005f7c0994481738ee6c22a88bf`) |
| R47 article | Radchenko, Dyabina & Palyulin, "Towards Deep Neural Network Models for the Prediction of the Blood-Brain Barrier Permeability for Diverse Organic Compounds" | https://www.mdpi.com/1420-3049/25/24/5901 |
| R47 supplement (download) | ZIP containing the modelling dataset and its reference list | https://www.mdpi.com/1420-3049/25/24/5901/s1 — ZIP SHA-256 `89d78bd4fe03f57e29b1a6eda31de44c6c1e1c4c46e00c1be337064dcb18e794` (379,175 bytes) |
| Supplement file 1 | `LogBBdataset529.txt` (42,549 bytes; SHA-256 `c3630ffbc9c093937503501243360f65bd42eab16fc9654efa75a124b1de4ffb`) | inside the ZIP above; columns `N, Structure, LogBB, Name, tissue, Ref`; 529 data rows |
| Supplement file 2 | `LogBBdataset529references.pdf` (374,360 bytes; SHA-256 `59063e2f8c1a64f287ea834d3a22648faadd01237bc749b4690d3297e02fd26f`) | "Supplementary Dataset References", numbered 1-103 — the upstream bibliography traced in Section 4 |

## 2. What R47 itself states (measurement context)

- **Endpoint definition (Section 1, Eq. 1):** LogBB is defined as `log Kp = log(Cbrain / Cplasma)`, a total-concentration brain-to-plasma ratio. The authors explicitly warn that reported ratios "may be based on the concentration or area under curve (AUC) values at different timepoints and in different experimental conditions" (citing Kerns & Di, main ref. 11), and that non-specific binding distorts the total ratio (main refs. 1, 3, 10).
- **Dataset construction (Sections 2.1 and 3.1):** the authors report compiling and checking literature data for 529 compounds. The supplement has partial matrix information but no dedicated species, dose, route or sampling-time fields (see Section 3).
- **Not upstream of R47:** the Brito-Sanchez et al. (2015) dataset (main ref. 26; B3DB token R25) was used by Radchenko only as an external validation set, "without any further curation" (Sections 2.1, 2.4.3, 3.1). It must not be treated as the source of R47 rows.
- **External-validation discrepancies (Section 2.4.3, Table 2):** the authors discuss differences between total and unbound concentrations (main refs. 79–80) and a descriptor-based estimate in an artificial-membrane paper (main ref. 81). This highlights risks when comparing compilations. It does not demonstrate that those values entered R47's 529-row dataset or the development subset. A computed value in a membrane study is not a measured membrane permeability.

## 3. Supplement field availability (aggregate only)

- `Ref` values present: all numbers 1-103 (103 distinct supplementary references; no others).
- `tissue` values present (distinct labels only): `Blood`, `blood`, `Plasma`, `plasma`, `Serum`, `serum`, and blank. The label is therefore present for a subset of rows, uses inconsistent capitalisation, and offers no species, sampling-time, dose/route, or total-vs-unbound field. **Species and sampling time are not recoverable from the R47 supplement itself**; they can only come from the upstream papers, and only where those papers state them.
- No per-compound or per-reference outcome/count assignment is made in this note, by design.

## 4. Upstream bibliography (supplementary references 1-103)

Working type is an abstract/title-level classification made for tracing, **not** a full-text verification: `P-IV` primary in-vivo animal distribution/PK; `P-PC` primary partition-coefficient/PBPK/toxicokinetics (tissue:air or tissue:plasma coefficients, inhalation); `P-IM` primary imaging/radiolabel distribution; `P-VI` primary in-vitro/binding/membrane; `MIX` mixed primary + comparison/compilation; `S-MOD` secondary compilation, QSAR/model, or review (re-reporting); `IND` indeterminate from title/abstract (full text not retrieved). Counts: P-IV 27, P-PC 15, P-IM 14, P-VI 2, MIX 10, S-MOD 27, IND 8.

Species/context columns preserve the first screen of 93 PubMed records and ten supplementary citations. A species mention is not necessarily the experimental species. `not stated*` means unknown in this screen. Route, single or repeated dosing, microdialysis and steady state do not establish when samples were collected.

| Supp. ref. | First author (year) | Source title (short) | Working type | Species stated in title/abstract | Context stated in title/abstract | Locator |
|---:|---|---|---|---|---|---|
| 1 | Zahlsen (1993) | Inhalation kinetics of C8 to C10 1-alkenes and iso-alkanes in the rat after repeated exposures | P-PC | rat | repeated exposure; inhalation | [doi:10.1111/j.1600-0773.1993.tb01557.x](https://doi.org/10.1111/j.1600-0773.1993.tb01557.x) · [PMID 8265521](https://pubmed.ncbi.nlm.nih.gov/8265521/) |
| 2 | Meulenberg (2000) | Empirical relations predicting human and rat tissue:air partition coefficients of volatile organic compounds | P-PC | rat, human | partition coefficient | [doi:10.1006/taap.2000.8929](https://doi.org/10.1006/taap.2000.8929) · [PMID 10873711](https://pubmed.ncbi.nlm.nih.gov/10873711/) |
| 3 | Zahlsen (1992) | Inhalation kinetics of C6 to C10 aliphatic, aromatic and naphthenic hydrocarbons in rat after repeated exposures | P-PC | rat | repeated exposure; inhalation | [doi:10.1111/j.1600-0773.1992.tb00534.x](https://doi.org/10.1111/j.1600-0773.1992.tb00534.x) · [PMID 1438030](https://pubmed.ncbi.nlm.nih.gov/1438030/) |
| 4 | Meulenberg (2003) | Relationship between olive oil:air, saline:air, and rat brain:air partition coefficients of organic solvents in vitro | P-PC | rat | in vitro; partition coefficient | [doi:10.1080/713853954](https://doi.org/10.1080/713853954) · [PMID 14514437](https://pubmed.ncbi.nlm.nih.gov/14514437/) |
| 5 | Kaneko (1997) | Partition coefficients and hepatic metabolism in vitro of 1- and 2-bromopropanes | P-PC | not stated* | in vitro; partition coefficient | [doi:10.1539/joh.39.341](https://doi.org/10.1539/joh.39.341) |
| 6 | Filser (2000) | Toxicokinetics of inhaled propylene in mouse, rat, and human | P-PC | rat, mouse, human | steady-state; inhalation; in vitro; partition coefficient | [doi:10.1006/taap.2000.9027](https://doi.org/10.1006/taap.2000.9027) · [PMID 11076695](https://pubmed.ncbi.nlm.nih.gov/11076695/) |
| 7 | Sweeney (2001) | Development of a preliminary physiologically based toxicokinetic (PBTK) model for 1,3-butadiene risk assessment | P-PC | rat, mouse, human | inhalation; in vitro | [doi:10.1016/s0009-2797(01)00177-6](https://doi.org/10.1016/s0009-2797(01)00177-6) · [PMID 11397398](https://pubmed.ncbi.nlm.nih.gov/11397398/) |
| 8 | Fiserova-Bergerova (1986) | Determination and prediction of tissue-gas partition coefficients | P-PC | not stated* | partition coefficient | [doi:10.1007/BF00378543](https://doi.org/10.1007/BF00378543) · [PMID 3721592](https://pubmed.ncbi.nlm.nih.gov/3721592/) |
| 9 | Kaneko (2000) | Partition coefficients for gasoline additives and their metabolites | P-PC | not stated* | partition coefficient | [doi:10.1539/joh.42.86](https://doi.org/10.1539/joh.42.86) |
| 10 | Krishnan (1992) | A physiologically based description of ethylene oxide dosimetry in the rat | P-PC | rat | intravenous; inhalation; partition coefficient | [doi:10.1177/074823379200800301](https://doi.org/10.1177/074823379200800301) · [PMID 1502695](https://pubmed.ncbi.nlm.nih.gov/1502695/) |
| 11 | James (1998) | In vitro hepatic metabolism of PCBTF: Development of Vmax and Km values and partition coefficients and their use in an inhalation PBPK model | P-PC | not stated* | inhalation; in vitro; partition coefficient | [doi:10.1080/089583798197880](https://doi.org/10.1080/089583798197880) |
| 12 | Dix (2001) | Disposition of propargyl alcohol in rat and mouse after intravenous, oral, dermal and inhalation exposure | P-IV | rat, mouse | intravenous; oral; inhalation; radiolabel/PET/SPECT | [doi:10.1080/00498250110053228](https://doi.org/10.1080/00498250110053228) · [PMID 11513248](https://pubmed.ncbi.nlm.nih.gov/11513248/) |
| 13 | Teo (1994) | Determination of tissue partition coefficients for volatile tissue-reactive chemicals: acrylonitrile and its metabolite 2-cyanoethylene oxide | P-PC | rat | partition coefficient | [doi:10.1006/taap.1994.1184](https://doi.org/10.1006/taap.1994.1184) · [PMID 8079360](https://pubmed.ncbi.nlm.nih.gov/8079360/) |
| 14 | Yamamoto (1999) | Synthesis and characterization of lipophilic 1-[18F]fluoroalkyl-2-nitroimidazoles for imaging hypoxia | P-IM | rat, mouse | intravenous; in vitro; partition coefficient | [doi:10.1248/bpb.22.590](https://doi.org/10.1248/bpb.22.590) · [PMID 10408232](https://pubmed.ncbi.nlm.nih.gov/10408232/) |
| 15 | Seimbille (2004) | Impact on estrogen receptor binding and target tissue uptake of [18F]fluorine substitution at the 16alpha-position of fulvestrant (faslodex; ICI 182,780) | P-IM | rat, human | radiolabel/PET/SPECT | [doi:10.1016/j.nucmedbio.2004.02.010](https://doi.org/10.1016/j.nucmedbio.2004.02.010) · [PMID 15246359](https://pubmed.ncbi.nlm.nih.gov/15246359/) |
| 16 | Hanson (1987) | Phenylpiperazine-based radiopharmaceuticals for brain imaging. 3. Synthesis and evaluation of radioiodinated 1-alkyl-4-phenylpiperazines | P-IM | rat, dog | not stated* | [doi:10.1021/jm00384a005](https://doi.org/10.1021/jm00384a005) · [PMID 3806601](https://pubmed.ncbi.nlm.nih.gov/3806601/) |
| 17 | Arendt (1987) | Determinants of benzodiazepine brain uptake: lipophilicity versus binding affinity | MIX | rat | in vitro | [doi:10.1007/BF02439589](https://doi.org/10.1007/BF02439589) · [PMID 2888155](https://pubmed.ncbi.nlm.nih.gov/2888155/) |
| 18 | Sako (1984) | Evaluation of [18F]-4-fluoroantipyrine as a new blood flow tracer for multiradionuclide autoradiography | P-IM | not stated* | partition coefficient; radiolabel/PET/SPECT | [doi:10.1038/jcbfm.1984.35](https://doi.org/10.1038/jcbfm.1984.35) · [PMID 6609931](https://pubmed.ncbi.nlm.nih.gov/6609931/) |
| 19 | Tramposch (1982) | Synthesis and tissue distribution study of iodine-labeled benzyl- and xylylamines | P-IV | rat | intravenous | [doi:10.1021/jm00349a022](https://doi.org/10.1021/jm00349a022) · [PMID 7108905](https://pubmed.ncbi.nlm.nih.gov/7108905/) |
| 20 | Blakey (1997) | Quantitative structure-pharmacokinetics relationships: I. Development of a whole-body physiologically based model to characterize changes in pharmacokinetics across a homologous series of ba | S-MOD | rat | steady-state | [doi:10.1023/a:1025771608474](https://doi.org/10.1023/a:1025771608474) · [PMID 9474530](https://pubmed.ncbi.nlm.nih.gov/9474530/) |
| 21 | Kelder (1999) | Polar molecular surface as a dominating determinant for oral absorption and brain penetration of drugs | S-MOD | not stated* | oral | [doi:10.1023/a:1015040217741](https://doi.org/10.1023/a:1015040217741) · [PMID 10554091](https://pubmed.ncbi.nlm.nih.gov/10554091/) |
| 22 | Zhu (2004) | The new PET imaging agent [11C]AFE is a selective serotonin transporter ligand with fast brain uptake kinetics | P-IM | rat | in vitro; partition coefficient; radiolabel/PET/SPECT | [doi:10.1016/j.nucmedbio.2004.07.003](https://doi.org/10.1016/j.nucmedbio.2004.07.003) · [PMID 15607480](https://pubmed.ncbi.nlm.nih.gov/15607480/) |
| 23 | Han (1998) | Pharmacokinetics of a new reversible proton pump inhibitor, YH1885, after intravenous and oral administrations to rats and dogs: hepatic first-pass effect in rats | P-IV | rat, mouse, dog, rabbit | intravenous; oral | [doi:10.1002/(sici)1099-081x(1998110)19:8<493::aid-bdd129>3.0.co;2-z](https://doi.org/10.1002/(sici)1099-081x(1998110)19:8<493::aid-bdd129>3.0.co;2-z) |
| 24 | Lapka (1991) | Pharmacokinetics and brain entry of alaptide, a novel nootropic agent, in mice, rats and rabbits | P-IV | rat, mouse, rabbit | intravenous; partition coefficient | [doi:10.1111/j.2042-7158.1991.tb03200.x](https://doi.org/10.1111/j.2042-7158.1991.tb03200.x) · [PMID 1687590](https://pubmed.ncbi.nlm.nih.gov/1687590/) |
| 25 | Ståhle (1993) | Pharmacokinetics and extracellular distribution to blood, brain, and muscle of alovudine (3’-fluorothymidine) and zidovudine in the rat studied by microdialysis | P-IV | rat | microdialysis | no DOI in supplement; no PubMed record found by DOI/title |
| 26 | Cheng (1993) | Distribution of spin-trapping compounds in rat blood and brain: in vivo microdialysis determination | P-IV | rat | microdialysis; steady-state; in vitro; partition coefficient | [doi:10.1016/0891-5849(93)90021-l](https://doi.org/10.1016/0891-5849(93)90021-l) · [PMID 8458582](https://pubmed.ncbi.nlm.nih.gov/8458582/) |
| 27 | Okuyama (1984) | The mode of action of analgesic drugs in adjuvant arthritic rats as an experimental model of chronic inflammatory pain: possible central analgesic action of acidic nonsteroidal antiinflammat | IND | rat | not stated* | [doi:10.1254/jjp.35.95](https://doi.org/10.1254/jjp.35.95) · [PMID 6146738](https://pubmed.ncbi.nlm.nih.gov/6146738/) |
| 28 | Bolander (1984) | Reevaluation of potency and pharmacokinetic properties of some lipid-soluble barbiturates with an EEG-threshold method | MIX | not stated* | not stated* | [doi:10.1111/j.1600-0773.1984.tb01892.x](https://doi.org/10.1111/j.1600-0773.1984.tb01892.x) · [PMID 6702466](https://pubmed.ncbi.nlm.nih.gov/6702466/) |
| 29 | Subramanian (2003) | Computational models to predict blood-brain barrier permeation and CNS activity | S-MOD | not stated* | not stated* | [doi:10.1023/b:jcam.0000017372.32162.37](https://doi.org/10.1023/b:jcam.0000017372.32162.37) · [PMID 15068364](https://pubmed.ncbi.nlm.nih.gov/15068364/) |
| 30 | de Lange (1994) | Critical factors of intracerebral microdialysis as a technique to determine the pharmacokinetics of drugs in rat brain | P-IV | rat | microdialysis; intravenous; in vitro | [doi:10.1016/0006-8993(94)90276-3](https://doi.org/10.1016/0006-8993(94)90276-3) · [PMID 7889356](https://pubmed.ncbi.nlm.nih.gov/7889356/) |
| 31 | Moerlein (1985) | Effect of lipophilicity on the in vivo localization of radiolabelled spiperone analogues | P-IM | not stated* | partition coefficient; radiolabel/PET/SPECT | [doi:10.1016/s0047-0740(85)80003-6](https://doi.org/10.1016/s0047-0740(85)80003-6) · [PMID 3833821](https://pubmed.ncbi.nlm.nih.gov/3833821/) |
| 32 | Abraham (1995) | Hydrogen-bonding | S-MOD | not stated* | partition coefficient | no DOI in supplement; no PubMed record found by DOI/title |
| 33 | Björkman (2002) | Prediction of the volume of distribution of a drug: which tissue-plasma partition coefficients are needed? | S-MOD | human | steady-state; partition coefficient | [doi:10.1211/002235702320402080](https://doi.org/10.1211/002235702320402080) · [PMID 12356278](https://pubmed.ncbi.nlm.nih.gov/12356278/) |
| 34 | Yoo (2000) | Pharmacokinetic disposition and tissue distribution of bisphenol A in rats after intravenous administration | P-IV | rat | steady-state; intravenous | [doi:10.1080/00984100050120415](https://doi.org/10.1080/00984100050120415) · [PMID 11032426](https://pubmed.ncbi.nlm.nih.gov/11032426/) |
| 35 | Nakazono (1991) | Study on brain uptake of local anesthetics in rats | P-IV | rat | steady-state; intravenous; partition coefficient | [doi:10.1248/bpb1978.14.605](https://doi.org/10.1248/bpb1978.14.605) · [PMID 1808237](https://pubmed.ncbi.nlm.nih.gov/1808237/) |
| 36 | Salminen (1997) | Relationship between immobilised artificial membrane chromatographic retention and the brain penetration of structurally diverse drugs | MIX | not stated* | partition coefficient | [doi:10.1016/s0731-7085(96)01883-3](https://doi.org/10.1016/s0731-7085(96)01883-3) · [PMID 8953490](https://pubmed.ncbi.nlm.nih.gov/8953490/) |
| 37 | Kudo (1997) | Intracerebral penetration of carteolol hydrochloride in rats | P-IV | rat | oral | [doi:10.1007/s002130050307](https://doi.org/10.1007/s002130050307) · [PMID 9226741](https://pubmed.ncbi.nlm.nih.gov/9226741/) |
| 38 | Tsuneizumi (1992) | Drug distribution between blood and brain as a determinant of antipsychotic drug effects | P-IV | rat | not stated* | [doi:10.1016/0006-3223(92)90085-e](https://doi.org/10.1016/0006-3223(92)90085-e) · [PMID 1360262](https://pubmed.ncbi.nlm.nih.gov/1360262/) |
| 39 | Young (1988) | Development of a new physicochemical model for brain penetration and its application to the design of centrally acting H2 receptor histamine antagonists | S-MOD | rat | steady-state | [doi:10.1021/jm00398a028](https://doi.org/10.1021/jm00398a028) · [PMID 2894467](https://pubmed.ncbi.nlm.nih.gov/2894467/) |
| 40 | Javaid (1993) | Cocaine disposition in discrete regions of rat brain | P-IV | rat, human | not stated* | [doi:10.1002/bdd.2510140408](https://doi.org/10.1002/bdd.2510140408) · [PMID 8499585](https://pubmed.ncbi.nlm.nih.gov/8499585/) |
| 41 | Xie (1998) | Blood-brain barrier equilibration of codeine in rats studied with microdialysis | P-IV | rat | microdialysis; intravenous; in vitro | [doi:10.1023/a:1011929910782](https://doi.org/10.1023/a:1011929910782) · [PMID 9587953](https://pubmed.ncbi.nlm.nih.gov/9587953/) |
| 42 | Poulin (2000) | A priori prediction of tissue:plasma partition coefficients of drugs to facilitate the use of physiologically- based pharmacokinetic models in drug discovery | S-MOD | not stated* | partition coefficient | [doi:10.1002/(SICI)1520-6017(200001)89:1<16::AID-JPS3>3.0.CO;2-E](https://doi.org/10.1002/(SICI)1520-6017(200001)89:1<16::AID-JPS3>3.0.CO;2-E) |
| 43 | Csanády (2002) | Distribution and unspecific protein binding of the xenoestrogens bisphenol A and daidzein | MIX | human | partition coefficient | [doi:10.1007/s00204-002-0339-5](https://doi.org/10.1007/s00204-002-0339-5) · [PMID 12107647](https://pubmed.ncbi.nlm.nih.gov/12107647/) |
| 44 | Platts (2001) | Correlation and prediction of a large blood-brain distribution data set--an LFER study | S-MOD | not stated* | not stated* | [doi:10.1016/s0223-5234(01)01269-7](https://doi.org/10.1016/s0223-5234(01)01269-7) · [PMID 11672881](https://pubmed.ncbi.nlm.nih.gov/11672881/) |
| 45 | Glynn (1998) | In vitro blood-brain barrier permeability of nevirapine compared to other HIV antiretroviral agents | P-VI | not stated* | in vitro | [doi:10.1021/js970291i](https://doi.org/10.1021/js970291i) · [PMID 9523983](https://pubmed.ncbi.nlm.nih.gov/9523983/) |
| 46 | Mahar Doan (2004) | Steady-state brain concentrations of antihistamines in rats: interplay of membrane permeability, P-glycoprotein efflux and plasma protein binding | P-IV | rat | steady-state; intravenous; in vitro | [doi:10.1159/000079137](https://doi.org/10.1159/000079137) · [PMID 15331914](https://pubmed.ncbi.nlm.nih.gov/15331914/) |
| 47 | Poulin (2002) | Prediction of pharmacokinetics prior to in vivo studies. II. Generic physiologically based pharmacokinetic models of drug disposition | S-MOD | rat | intravenous; in vitro; partition coefficient | [doi:10.1002/jps.10128](https://doi.org/10.1002/jps.10128) · [PMID 11977112](https://pubmed.ncbi.nlm.nih.gov/11977112/) |
| 48 | Kalvass (2007) | Use of plasma and brain unbound fractions to assess the extent of brain distribution of 34 drugs: comparison of unbound concentration ratios to in vivo p-glycoprotein efflux ratios | MIX | mouse | steady-state | [doi:10.1124/dmd.106.012294](https://doi.org/10.1124/dmd.106.012294) · [PMID 17237155](https://pubmed.ncbi.nlm.nih.gov/17237155/) |
| 49 | Mitterhauser (2004) | Biological evaluation of 2'-[18F]fluoroflumazenil ([18F]FFMZ), a potential GABA receptor ligand for PET | P-IM | not stated* | not stated* | [doi:10.1016/j.nucmedbio.2003.09.003](https://doi.org/10.1016/j.nucmedbio.2003.09.003) · [PMID 15013496](https://pubmed.ncbi.nlm.nih.gov/15013496/) |
| 50 | Levêque (2001) | Biodistribution, binding specificity and metabolism of [18F]fluoroethylflumazenil in rodents | P-IM | not stated* | not stated* | [doi:10.1016/s0969-8051(01)00251-7](https://doi.org/10.1016/s0969-8051(01)00251-7) · [PMID 11578902](https://pubmed.ncbi.nlm.nih.gov/11578902/) |
| 51 | Wójcikowski (2002) | Thioridazine-fluoxetine interaction at the level of the distribution process in vivo | P-IV | rat | in vitro | [PMID 12866720](https://pubmed.ncbi.nlm.nih.gov/12866720/) |
| 52 | Gómez (1995) | Disposition kinetics of HEPP in rats after intravenous, oral, and intraperitoneal administration. Correlation of plasma and brain levels with the anticonvulsant effect | P-IV | rat | steady-state; intravenous; oral | [doi:10.1002/bdd.2510160203](https://doi.org/10.1002/bdd.2510160203) · [PMID 7780049](https://pubmed.ncbi.nlm.nih.gov/7780049/) |
| 53 | Waterhouse (1998) | In vivo evaluation of [123I]-8-[4-[2-(5-iodothienyl)]-4-oxobutyl]-3-methyl-1-phenyl-1,3 ,8-tri azaspiro[4.5]decan-4-one as a potential dopamine D2 receptor radioligand for SPECT | P-IM | not stated* | not stated* | [doi:10.1016/s0969-8051(97)00137-6](https://doi.org/10.1016/s0969-8051(97)00137-6) · [PMID 9466366](https://pubmed.ncbi.nlm.nih.gov/9466366/) |
| 54 | Waterhouse (1997) | Halogenated 4-(phenoxymethyl)piperidines as potential radiolabeled probes for sigma-1 receptors: in vivo evaluation of [123I]-1-(iodopropen-2-yl)-4-[(4-cyanophenoxy)methyl]pip eri dine | P-IM | rat | in vitro; radiolabel/PET/SPECT | [doi:10.1021/jm960720+](https://doi.org/10.1021/jm960720+) · [PMID 9171875](https://pubmed.ncbi.nlm.nih.gov/9171875/) |
| 55 | Yazdanian (1999) | Blood-brain barrier properties of human immunodeficiency virus antiretrovirals | S-MOD | human | not stated* | [doi:10.1021/js990174i](https://doi.org/10.1021/js990174i) · [PMID 10514337](https://pubmed.ncbi.nlm.nih.gov/10514337/) |
| 56 | Castel-Branco (2003) | Relationship between plasma and brain levels and the anticonvulsant effect of lamotrigine in rats | P-IV | rat | not stated* | [doi:10.1016/j.ejphar.2003.09.065](https://doi.org/10.1016/j.ejphar.2003.09.065) · [PMID 14660018](https://pubmed.ncbi.nlm.nih.gov/14660018/) |
| 57 | Oldendorf (1972) | Blood-brain barrier: penetration of morphine, codeine, heroin, and methadone after carotid injection | P-IV | rat | intravenous | [doi:10.1126/science.178.4064.984](https://doi.org/10.1126/science.178.4064.984) · [PMID 5084666](https://pubmed.ncbi.nlm.nih.gov/5084666/) |
| 58 | Baudry (1997) | Stereoselective passage of mefloquine through the blood-brain barrier in the rat | P-IV | rat | not stated* | [doi:10.1111/j.2042-7158.1997.tb06047.x](https://doi.org/10.1111/j.2042-7158.1997.tb06047.x) · [PMID 9401943](https://pubmed.ncbi.nlm.nih.gov/9401943/) |
| 59 | Rivière (2000) | Disposition of methamphetamine and its metabolite amphetamine in brain and other tissues in rats after intravenous administration | P-IV | rat | intravenous | no DOI in supplement; no PubMed record found by DOI/title |
| 60 | Aravagiri (1999) | Pharmacokinetics and tissue distribution of olanzapine in rats | P-IV | rat | single dose; oral | [doi:10.1002/1099-081x(199911)20:8<369::aid-bdd200>3.0.co;2-6](https://doi.org/10.1002/1099-081x(199911)20:8<369::aid-bdd200>3.0.co;2-6) · [PMID 10870093](https://pubmed.ncbi.nlm.nih.gov/10870093/) |
| 61 | Raje (2003) | Evaluation of the blood-brain barrier transport, population pharmacokinetics, and brain distribution of benztropine analogs and cocaine using in vitro and in vivo techniques | MIX | rat | in vitro; partition coefficient | [doi:10.1124/jpet.103.053504](https://doi.org/10.1124/jpet.103.053504) · [PMID 12966155](https://pubmed.ncbi.nlm.nih.gov/12966155/) |
| 62 | Proksch (2000) | The effect of rate of drug administration on the extent and time course of phencyclidine distribution in rat brain, testis, and serum | P-IV | rat | not stated* | no DOI in supplement; no PubMed record found by DOI/title |
| 63 | Bickel (1980) | Drug distribution as a function of binding competition. Experiments with the distribution dialysis technique | P-VI | not stated* | in vitro | [doi:10.1111/j.2042-7158.1980.tb13035.x](https://doi.org/10.1111/j.2042-7158.1980.tb13035.x) · [PMID 6107337](https://pubmed.ncbi.nlm.nih.gov/6107337/) |
| 64 | Doze (2002) | Synthesis and evaluation of radiolabeled antagonists for imaging of beta-adrenoceptors in the brain with PET | P-IM | rat | radiolabel/PET/SPECT | [doi:10.1016/S0197-0186(01)00081-X](https://doi.org/10.1016/S0197-0186(01)00081-X) · [PMID 11738481](https://pubmed.ncbi.nlm.nih.gov/11738481/) |
| 65 | Wala (2000) | Pharmacokinetics of the peripheral benzodiazepine receptor antagonist, PK 11195, in rats. The effect of dose and gender | P-IV | rat | intravenous; in vitro | [doi:10.1006/phrs.1999.0617](https://doi.org/10.1006/phrs.1999.0617) · [PMID 10704271](https://pubmed.ncbi.nlm.nih.gov/10704271/) |
| 66 | Dutta (1998) | Steady-state propofol brain:plasma and brain:blood partition coefficients and the effect-site equilibration paradox | P-PC | rat, human | steady-state; partition coefficient | [doi:10.1093/bja/81.3.422](https://doi.org/10.1093/bja/81.3.422) · [PMID 9861134](https://pubmed.ncbi.nlm.nih.gov/9861134/) |
| 67 | Haddad (1998) | Physiologically-based pharmacokinetic modeling of pyrene in the rat | P-PC | rat | oral; in vitro; partition coefficient | [doi:10.1016/s1382-6689(98)00008-8](https://doi.org/10.1016/s1382-6689(98)00008-8) · [PMID 21781871](https://pubmed.ncbi.nlm.nih.gov/21781871/) |
| 68 | Lourenco (2001) | Characterization of r-[11C]rolipram for PET imaging of phosphodieterase-4: in vivo binding, metabolism, and dosimetry studies in rats | P-IM | rat, human | radiolabel/PET/SPECT | [doi:10.1016/s0969-8051(01)00206-2](https://doi.org/10.1016/s0969-8051(01)00206-2) · [PMID 11395307](https://pubmed.ncbi.nlm.nih.gov/11395307/) |
| 69 | Zhang (1996) | Synthesis and evaluation of two positron-labeled nitric oxide synthase inhibitors, S-[11C]methylisothiourea and S-(2-[18F]fluoroethyl)isothiourea, as potential positron emission tomography t | P-IM | rat | in vitro; radiolabel/PET/SPECT | [doi:10.1021/jm960481q](https://doi.org/10.1021/jm960481q) · [PMID 8978842](https://pubmed.ncbi.nlm.nih.gov/8978842/) |
| 70 | Caccia (1984) | Kinetics and distribution of the beta-adrenergic agonist salbutamol in rat brain | P-IV | rat | not stated* | [doi:10.1111/j.2042-7158.1984.tb06941.x](https://doi.org/10.1111/j.2042-7158.1984.tb06941.x) · [PMID 6144759](https://pubmed.ncbi.nlm.nih.gov/6144759/) |
| 71 | Washington (2000) | The disposition of saquinavir in normal and P-glycoprotein deficient mice, rats, and in cultured cells | MIX | rat, mouse | oral | [PMID 10950849](https://pubmed.ncbi.nlm.nih.gov/10950849/) |
| 72 | Hosseini-Yeganeh (2001) | Tissue distribution of terbinafine in rats | P-IV | rat | steady-state; intravenous; partition coefficient | [doi:10.1002/jps.1132](https://doi.org/10.1002/jps.1132) · [PMID 11745740](https://pubmed.ncbi.nlm.nih.gov/11745740/) |
| 73 | Wilkinson (1993) | Accumulation of theophylline, theobromine and paraxanthine in the fetal rat brain following a single oral dose of caffeine | P-IV | rat, human | single dose; oral | [doi:10.1016/0165-3806(93)90023-4](https://doi.org/10.1016/0165-3806(93)90023-4) · [PMID 8261611](https://pubmed.ncbi.nlm.nih.gov/8261611/) |
| 74 | Rose (2002) | Modeling blood-brain barrier partitioning using the electrotopological state | S-MOD | not stated* | not stated* | [doi:10.1021/ci010127n](https://doi.org/10.1021/ci010127n) · [PMID 12086527](https://pubmed.ncbi.nlm.nih.gov/12086527/) |
| 75 | Yap (2005) | Quantitative Structure-Pharmacokinetic Relationships for drug distribution properties by using general regression neural network | S-MOD | human | not stated* | [doi:10.1002/jps.20232](https://doi.org/10.1002/jps.20232) · [PMID 15761939](https://pubmed.ncbi.nlm.nih.gov/15761939/) |
| 76 | Narayanan (2005) | In silico ADME modelling: prediction models for blood-brain barrier permeation using a systematic variable selection method | S-MOD | not stated* | not stated* | [doi:10.1016/j.bmc.2005.01.061](https://doi.org/10.1016/j.bmc.2005.01.061) · [PMID 15781411](https://pubmed.ncbi.nlm.nih.gov/15781411/) |
| 77 | Lin (1994) | Blood-brain barrier permeability and in vivo activity of partial agonists of benzodiazepine receptor: a study of L-663,581 and its metabolites in rats | IND | rat | not stated* | no DOI in supplement; no PubMed record found by DOI/title |
| 78 | Garg (2006) | In silico prediction of blood brain barrier permeability: an Artificial Neural Network model | S-MOD | not stated* | steady-state | [doi:10.1021/ci050303i](https://doi.org/10.1021/ci050303i) · [PMID 16426064](https://pubmed.ncbi.nlm.nih.gov/16426064/) |
| 79 | Luco (1999) | Prediction of the brain-blood distribution of a large set of drugs from structurally derived descriptors using partial least-squares (PLS) modeling | S-MOD | not stated* | not stated* | [doi:10.1021/ci980411n](https://doi.org/10.1021/ci980411n) · [PMID 10192950](https://pubmed.ncbi.nlm.nih.gov/10192950/) |
| 80 | Richardson (2007) | Structure-activity relationships of SERMs optimized for uterine antagonism and ovarian safety | IND | not stated* | not stated* | [doi:10.1016/j.bmcl.2007.04.044](https://doi.org/10.1016/j.bmcl.2007.04.044) · [PMID 17482463](https://pubmed.ncbi.nlm.nih.gov/17482463/) |
| 81 | Zhang (2008) | QSAR modeling of the blood-brain barrier permeability for diverse organic compounds | S-MOD | not stated* | not stated* | [doi:10.1007/s11095-008-9609-0](https://doi.org/10.1007/s11095-008-9609-0) · [PMID 18553217](https://pubmed.ncbi.nlm.nih.gov/18553217/) |
| 82 | Deák (2008) | Physico-chemical characterization of a novel group of dopamine D(3)/D(2) receptor ligands, potential atypical antipsychotic agents | IND | rat | partition coefficient | [doi:10.1016/j.jpba.2008.06.021](https://doi.org/10.1016/j.jpba.2008.06.021) · [PMID 18692339](https://pubmed.ncbi.nlm.nih.gov/18692339/) |
| 83 | Hemmateenejad (2006) | Accurate prediction of the blood-brain partitioning of a large set of solutes using ab initio calculations and genetic neural network modeling | S-MOD | not stated* | not stated* | [doi:10.1002/jcc.20437](https://doi.org/10.1002/jcc.20437) · [PMID 16721721](https://pubmed.ncbi.nlm.nih.gov/16721721/) |
| 84 | Hou (2003) | ADME evaluation in drug discovery. 3. Modeling blood-brain barrier partitioning using simple molecular descriptors | S-MOD | not stated* | partition coefficient | [doi:10.1021/ci034134i](https://doi.org/10.1021/ci034134i) · [PMID 14632466](https://pubmed.ncbi.nlm.nih.gov/14632466/) |
| 85 | Muehlbacher (2011) | Qualitative prediction of blood-brain barrier permeability on a large and refined dataset | S-MOD | not stated* | not stated* | [doi:10.1007/s10822-011-9478-1](https://doi.org/10.1007/s10822-011-9478-1) · [PMID 22109848](https://pubmed.ncbi.nlm.nih.gov/22109848/) |
| 86 | Polli (2003) | P-glycoprotein influences the brain concentrations of cetirizine (Zyrtec), a second-generation non-sedating antihistamine | MIX | mouse | in vitro | [doi:10.1002/jps.10453](https://doi.org/10.1002/jps.10453) · [PMID 14502547](https://pubmed.ncbi.nlm.nih.gov/14502547/) |
| 87 | Garberg (2005) | In vitro models for the blood-brain barrier | S-MOD | rat, mouse, human | in vitro | [doi:10.1016/j.tiv.2004.06.011](https://doi.org/10.1016/j.tiv.2004.06.011) · [PMID 15713540](https://pubmed.ncbi.nlm.nih.gov/15713540/) |
| 88 | Zagol-Ikapitte (2011) | Determination of 3-methoxysalicylamine levels in mouse plasma and tissue by liquid chromatography-tandem mass spectrometry: application to in vivo pharmacokinetics studies | MIX | mouse | oral | [doi:10.1016/j.jchromb.2011.03.026](https://doi.org/10.1016/j.jchromb.2011.03.026) · [PMID 21489890](https://pubmed.ncbi.nlm.nih.gov/21489890/) |
| 89 | Winkler (2004) | Modelling blood-brain barrier partitioning using Bayesian neural nets | S-MOD | not stated* | not stated* | [doi:10.1016/j.jmgm.2004.03.010](https://doi.org/10.1016/j.jmgm.2004.03.010) · [PMID 15182809](https://pubmed.ncbi.nlm.nih.gov/15182809/) |
| 90 | Abraham (1994) | Hydrogen bonding. 33. Factors that influence the distribution of solutes between blood and brain | S-MOD | not stated* | not stated* | [doi:10.1002/jps.2600830915](https://doi.org/10.1002/jps.2600830915) · [PMID 7830242](https://pubmed.ncbi.nlm.nih.gov/7830242/) |
| 91 | Mente (2005) | A recursive-partitioning model for blood-brain barrier permeation | S-MOD | not stated* | not stated* | [doi:10.1007/s10822-005-9001-7](https://doi.org/10.1007/s10822-005-9001-7) · [PMID 16331406](https://pubmed.ncbi.nlm.nih.gov/16331406/) |
| 92 | Van Damme (2008) | Prediction of blood-brain partitioning: a model based on ab initio calculated quantum chemical descriptors | S-MOD | not stated* | not stated* | [doi:10.1016/j.jmgm.2007.11.004](https://doi.org/10.1016/j.jmgm.2007.11.004) · [PMID 18178493](https://pubmed.ncbi.nlm.nih.gov/18178493/) |
| 93 | Bendels (2008) | In silico prediction of brain and CSF permeation of small molecules using PLS regression models | S-MOD | rat | steady-state | [doi:10.1016/j.ejmech.2007.11.011](https://doi.org/10.1016/j.ejmech.2007.11.011) · [PMID 18206268](https://pubmed.ncbi.nlm.nih.gov/18206268/) |
| 94 | Timmermans (1977) | Lipophilicity and brain disposition of clonidine and structurally related imidazolidines | P-IV | rat | intravenous; partition coefficient | [doi:10.1007/BF00500963](https://doi.org/10.1007/BF00500963) · [PMID 600309](https://pubmed.ncbi.nlm.nih.gov/600309/) |
| 95 | Perleberg (2004) | Development of a physiologically based pharmacokinetic model for decane, a constituent of jet propellent-8 | P-PC | rat | in vitro; partition coefficient | [doi:10.1080/08958370490490473](https://doi.org/10.1080/08958370490490473) · [PMID 16036747](https://pubmed.ncbi.nlm.nih.gov/16036747/) |
| 96 | Konovalov (2007) | Benchmarking of QSAR models for blood-brain barrier permeation | S-MOD | not stated* | not stated* | [doi:10.1021/ci700100f](https://doi.org/10.1021/ci700100f) · [PMID 17602606](https://pubmed.ncbi.nlm.nih.gov/17602606/) |
| 97 | West (2012) | Differential effects of procaspase-3 activating compounds in the induction of cancer cell death | IND | not stated* | not stated* | [doi:10.1021/mp200673n](https://doi.org/10.1021/mp200673n) · [PMID 22486564](https://pubmed.ncbi.nlm.nih.gov/22486564/) |
| 98 | García-Osta (2012) | Phosphodiesterases as therapeutic targets for Alzheimer's disease | S-MOD | not stated* | not stated* | [doi:10.1021/cn3000907](https://doi.org/10.1021/cn3000907) · [PMID 23173065](https://pubmed.ncbi.nlm.nih.gov/23173065/) |
| 99 | Yeh (2013) | Imaging epigenetic regulation by histone deacetylases in the brain using PET/MRI with &#xb9;&#x2078;F-FAHA | P-IM | not stated* | not stated* | [doi:10.1016/j.neuroimage.2012.09.019](https://doi.org/10.1016/j.neuroimage.2012.09.019) · [PMID 22995777](https://pubmed.ncbi.nlm.nih.gov/22995777/) |
| 100 | Bricker (2012) | Evaluation of the behavioral and pharmacokinetic profile of SYA013, a homopiperazine analog of haloperidol in rats | MIX | rat, mouse | not stated* | [doi:10.1016/j.pbb.2012.05.003](https://doi.org/10.1016/j.pbb.2012.05.003) · [PMID 22588199](https://pubmed.ncbi.nlm.nih.gov/22588199/) |
| 101 | Lee (2014) | Rational design of a structural framework with potential use to develop chemical reagents that target and modulate multiple facets of Alzheimer's disease | IND | not stated* | in vitro | [doi:10.1021/ja409801p](https://doi.org/10.1021/ja409801p) · [PMID 24397771](https://pubmed.ncbi.nlm.nih.gov/24397771/) |
| 102 | Seo (2014) | Image-guided synthesis reveals potent blood-brain barrier permeable histone deacetylase inhibitors | IND | human | radiolabel/PET/SPECT | [doi:10.1021/cn500021p](https://doi.org/10.1021/cn500021p) · [PMID 24780082](https://pubmed.ncbi.nlm.nih.gov/24780082/) |
| 103 | Ganesh (2014) | Lead optimization studies of cinnamic amide EP2 antagonists | IND | not stated* | not stated* | [doi:10.1021/jm5000672](https://doi.org/10.1021/jm5000672) · [PMID 24773616](https://pubmed.ncbi.nlm.nih.gov/24773616/) |

## 5. Secondary chains that stop a one-level trace

These supplementary references are themselves compilations/models, so any row citing them traces, at this level, to a secondary report — the primary experiment would require a further, compound-level step that is out of scope here:

- **Overlap with other B3DB tokens (same secondary paper used as an R source elsewhere):** supp. 78 = Garg & Verma 2006 (R12); supp. 81 = Zhang et al. 2008 (R36); supp. 83 = Hemmateenejad et al. 2006 (R45); supp. 84 = Hou & Xu 2003 (R48); supp. 85 = Muehlbacher et al. 2011 (R21); supp. 91 = Mente & Lombardo 2005 (R4); supp. 96 = Konovalov et al. 2007 (R38); supp. 29 = Subramanian & Kitchen 2003 (R29, not among the 34 regression tokens). R47 is therefore not independent of those tokens at the source level.
- **Possible Abraham lineage:** supp. 90 and 44 are leads for comparison with R3. Shared measurements are unverified. The calculated example in Section 2 concerns external validation only.
- **PBPK/partition modelling:** supp. 20, 42, 47 (and the P-PC block generally) report tissue partition coefficients that are partly modelled a priori; a brain:air or tissue:plasma coefficient from such a paper is not a sampled in-vivo brain:plasma concentration ratio at a stated time.
- **Reviews:** supp. 33, 55 and 98 carry a PubMed "Review" publication type. Reference 87 does not; its preliminary model tag concerns in-vitro BBB models, not publication type.

## 6. Unknowns and required next evidence (not collected here)

1. **Sampling time:** the supplement lacks a time field. A comparable-time-point stratum cannot be built from R47 alone.
2. **Species:** stated in the traced title/abstract for 66/103 references (predominantly rat; also mouse, human, dog, rabbit, fetal rat in individual titles/abstracts); unstated in the traced record for 37.
3. **Matrix basis:** the supplement distinguishes blood, plasma and serum where specified, but the label alone does not establish total vs unbound concentrations or brain homogenate vs interstitial fluid.
4. **Primary conditions for P-PC/P-IM/P-VI sources** (in-vitro equilibration, imaging time window, membrane system) are paper-specific and were not extracted beyond title/abstract words; full texts would be needed, source by source.
5. **PubMed coverage:** the first pass left ten citations unmatched. Independent review added seven identifiers below, bringing coverage to at least 100/103. References 5, 9 and 11 remain unresolved. Additional identifiers do not upgrade the original title-only evidence.

| Supplement reference | PMID verified during review |
|---|---|
| 23 | [9840211](https://pubmed.ncbi.nlm.nih.gov/9840211/) |
| 25 | [8483107](https://pubmed.ncbi.nlm.nih.gov/8483107/) |
| 32 | [8872456](https://pubmed.ncbi.nlm.nih.gov/8872456/) |
| 42 | [10664535](https://pubmed.ncbi.nlm.nih.gov/10664535/) |
| 59 | [10688621](https://pubmed.ncbi.nlm.nih.gov/10688621/) |
| 62 | [10859146](https://pubmed.ncbi.nlm.nih.gov/10859146/) |
| 77 | [7996426](https://pubmed.ncbi.nlm.nih.gov/7996426/) |

## Provenance

For the authorized development trace, a repeat request to the publisher
returned HTTP 403. The previously retrieved archive matched the original
SHA-256, as did both extracted files. Restore the verified archive at
`$DATA/BBB_permeability/phase6-r47-v1/raw/supplement.zip` for offline use.
The [snapshot configuration](../config/supplement_trace.yaml) pins the
archive, member, structure index and development audit. Reproduce from
the project directory:

```sh
snakemake logs/trace_sources.run --use-conda --cores 1 --allowed-rules trace_supplement trace_sources
```

The source table counts literal citation fields and case-normalized tissue
labels only for exact matches. An empty matrix label remains unknown. These
are supplement annotations, not verified experimental conditions. Keep
names, structure-level links and the archive local.

R47 article and supplement retrieved 2026-12-20 from the MDPI URLs in Section 1 (checksums there). Supplementary reference list transcribed from `LogBBdataset529references.pdf`; PubMed title/abstract/publication-type metadata retrieved via NCBI E-utilities by DOI (93/103 matched). B3DB-side locators use the pinned commit in Section 1 and the already-produced `data/reference_catalog.tsv` / `results/reference_support.tsv`. No compound-level assignment, outcome extraction, model fitting, test access, or commit was performed.
