# Phase 2 — B3DB acquisition and PubChem linkage

The workflow implements the initial inputs and identity rules in
[decisions.md](decisions.md). Its endpoint is agreement with the published
B3DB binary benchmark. A benchmark row is a curated aggregate; its label,
reference text and any reported aggregate logBB are preserved without creating
an individual experimental observation.

## Reproduce the snapshot

From `BBB_permeability/`, replay the QC target with Snakemake 9 and Conda.
This target does not invoke dataset tracking:

```sh
conda activate genomic-variants
snakemake -n --use-conda --cores 1 results/linkage_qc.tsv
snakemake --use-conda --cores 1 results/linkage_qc.tsv
snakemake -n --use-conda --cores 1 results/linkage_qc.tsv
```

`$DATA` must point to the datasets root. The run uses Snakemake 9.24.0 and
the `bbb-linkage` rule environment (Python 3.12.16 and RDKit 2026.09.3);
the [environment definition](../envs/bbb-linkage.yaml) and
[explicit Linux lock](../envs/bbb-linkage.linux-64.pin.txt) are paired. If
the system's Conda CA configuration is empty, set `SSL_CERT_FILE`,
`CURL_CA_BUNDLE` and `REQUESTS_CA_BUNDLE` to its valid CA bundle for the run.

1. `verify_benchmark_source` reads the frozen TSV and its HTTP metadata,
   verifies size, SHA-256 and Git blob SHA-1, and then checks the UTF-8 header, unique
   source IDs, allowed classes and curation groups before issuing a receipt.
   The pinned file at `75dab1cc607bb7a03f3de5c576cffd223e767844` was verified
   as blob `ae21ca402d571dd5373d21061acef789533bb54f`: 2,635,683 bytes,
   7,807 records, SHA-256
   `47a160aea1551423ead2aab70b301fb1646aea03cf151fd614eb37c78fa55b82`.
2. `acquire_pubchem_identities` checks the validated receipt before requesting
   CID, InChI, full InChIKey and stereo-aware SMILES from PUG-REST. In replay
   it resolves the same requests from the frozen response inventory with no
   network access. The initial acquisition batched distinct CID and InChIKey
   requests at at most four requests per second, with bounded retries and
   slower pacing on throttling. For incomplete batches it checked unresolved
   keys in singleton requests. A
   syntactically valid `PUGREST.NotFound` on a singleton request is an
   identifier no-match. A network error, invalid body or exhausted retry
   budget fails the acquisition rule; it does not publish a completed index
   or write any scientific negative.
3. `link_benchmark` verifies frozen response hashes, reconciles evidence rows
   to their source identifiers, and writes the tables and manifest. On
   restart, replay verifies cached responses instead of replacing them.
   Each response cache JSON contains the byte-exact HTTP body encoded as
   Base64 with its request URL, access time, HTTP status and SHA-256.

Raw inputs are under `$DATA/BBB_permeability/phase2-2026-12-18-v1/raw/`.
The persistent allowlist is
`$DATA/BBB_permeability/phase2-2026-12-18-v1/frozen_source_manifest.tsv`,
seeded byte-for-byte from the independently verified workflow manifest
(SHA-256 `aeb77073ee6421410b5357c3e87a22e646a7bfb0c875b3b97142f6deaf811db7`).
Snakemake does not regenerate this allowlist. If it, a frozen response, the
benchmark TSV or its HTTP metadata is missing, or a hash or request inventory
differs, replay fails; restore the original verified files rather than
fetching replacements. Any later, separately authorized initial acquisition
must use a new snapshot directory and explicitly opt in with
`PHASE2_ACQUIRE_SNAPSHOT` set to its absolute path. After the first verified
run, freeze its manifest and retire its `.open-acquisition` marker before replay.
If the target is already up to date, add `--forcerun verify_benchmark_source`
to the QC-target command to revalidate the frozen inputs rather than accepting
a Snakemake no-op.

Receipts and the lookup index are local ignored files under `cache/`; package
and command logs and per-rule logs stay under the ignored `logs/` directory.

## Identity and cohort rules

- A reported CID is checked as supplied. A record without a reported CID can
  be queried by the full key from its reported standard InChI. A returned
  substitute CID does not replace a supplied CID. No name-based, connectivity
  or parent matching is used.
- An accepted record has one candidate with the same full standard InChI and
  InChIKey as the source structure, and the same canonical isomeric graph
  from the source and returned SMILES. A supplied B3DB InChI must also agree
  with its source SMILES. Canonical SMILES comparison normalizes representation
  for the equality check; neither structure is neutralized, desalted,
  tautomerized, or assigned missing stereo. The compound table retains the
  PubChem SMILES as returned. Source identifiers and SMILES remain in evidence.
- Quarantine inaccessible identities (after a confirmed PubChem no-match),
  absent or invalid identifiers, discordant structure or lookup results,
  unspecified stereochemistry and unresolved multi-component structures.
  A repeated key cannot silently combine different canonical graphs or
  multiple accepted CIDs. If eligible labels disagree within the same cohort
  for a verified identity, retain the rows and quarantine the conflict.
- A and B remain distinguishable within the primary cohort; C is designated
  transfer-only and D is kept in the evidence table for audit without making
  PubChem requests for its rows. Identity linkage does not assign split
  membership or approve a C evaluation. QC reports observed exact-identity
  overlap and identical reference-field overlap between primary and transfer
  cohorts. Reference-field equality is not paper- or assay-level independence.

## Outputs and tracking handoff

| File | Contents |
|---|---|
| [`data/source_manifest.tsv`](../data/source_manifest.tsv) | One source row for the validated TSV and one row for each PubChem response used to build the index. `raw_locator` is relative to `$DATA`; `sha256` hashes the decoded payload and `container_sha256` hashes the PubChem cache JSON. `source_version` for PubChem is the recorded access time, since the service is live. License, citation, request IDs and configuration/environment hashes are included. |
| [`data/compounds.tsv`](../data/compounds.tsv) | One row per accepted structure identity (`compound_id` is the full InChIKey). No modeling labels or descriptors. PubChem structures are retained without a project standardization step. |
| [`data/evidence.tsv`](../data/evidence.tsv) | Exactly one row per source record, including every quarantine and group D exclusion. The source record ID and terminal TSV line index locate the original row. Candidate CIDs and request IDs locate the complete returned identities, including discordant candidates. Assay-level metadata are marked unavailable for these aggregate records. |
| [`results/linkage_qc.tsv`](../results/linkage_qc.tsv) | Reconciliation totals and detailed counts by curation group, class, disposition, method and reason, plus source-field coverage and exact-overlap diagnostics. |

The manifest is the dataset lineage handoff for MLOps. It does not include
the separate B3DB 2025 addition or any of the other Phase 1 candidate sources.
MLflow dataset logging is handled separately.

## Verified linkage results — 2026-12-18

The initial dry run, full Snakemake 9.24.0 execution with `--use-conda`,
and final no-op dry run passed. The rule environment matched the explicit
Conda lock. The manifest lists 1,772 raw input objects: the B3DB TSV and
1,771 PubChem responses (150 HTTP 200 and 1,621 typed HTTP 404, including
batch failures that were resolved per key). The final execution made
1,343 HTTP requests and reused cached responses for the rest. All manifest
payload sizes and SHA-256 values, and all PubChem container hashes, were
checked against the frozen files.

| B3DB group | Source rows | Matched | Quarantined | Excluded | Published classes among matches (BBB+ / BBB−) |
|---|---:|---:|---:|---:|---:|
| A | 1,058 | 624 | 434 | 0 | 563 / 61 |
| B | 3,621 | 1,668 | 1,953 | 0 | 1,279 / 389 |
| C | 3,077 | 1,395 | 1,682 | 0 | 807 / 588 |
| D | 51 | 0 | 0 | 51 | — |
| **Total** | **7,807** | **3,687** | **4,069** | **51** | **2,649 / 1,038** |

The 3,687 matches are distinct accepted identities; 2,292 are in A+B.
No exact accepted identity in C overlaps with A+B. This does not establish
independence at the parent, scaffold, publication or assay level. No primary
experimental observations were reconstructed from the benchmark aggregates.

Quarantine reasons were unspecified source stereochemistry (2,355), confirmed
PubChem identifier no-match (1,595), structural disagreement (115), unresolved
multi-component structures (3), and multiple PubChem candidates (1). None
were relabeled or relaxed into the accepted cohort. The unresolved structures
would need separate scientific review and approval before any new adjudication
rule is used; the completed linkage run does not require such a change.

| Workflow output | SHA-256 |
|---|---|
| `data/source_manifest.tsv` | `aeb77073ee6421410b5357c3e87a22e646a7bfb0c875b3b97142f6deaf811db7` |
| `data/compounds.tsv` | `bd3cd7eb49e47e4c7fa34c0033b16163acdf649ab65155357a92f5c89b061fe7` |
| `data/evidence.tsv` | `4733258288e27a3c04ea6c14e719b91b311b91388c76b9028dac8dacf223f535` |
| `results/linkage_qc.tsv` | `f17de7ba30d114ae2d0c272b17190ea874394e7433f031f15afc11c5b25b085b` |

The review replay ran only `results/linkage_qc.tsv`: all three rules completed,
PubChem used 1,771 frozen responses with zero HTTP requests, and all four
output hashes remained identical. Temporary fixtures checked a missing
manifest, missing or corrupted source inputs, missing HTTP metadata, and
missing, corrupted or unlisted PubChem responses without calling a downloader.
