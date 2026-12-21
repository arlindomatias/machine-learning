# AID 1845228 identity confirmation and holdout gate

The December 21, 2026 [decision](decisions.md) authorizes identity confirmation
and holdout protection before an independent review. This gate has no
outcome-reading entry point. Its candidate file is a proposal for review and
every gate manifest explicitly records `outcome_access: false`.

## Integration contract

Load `config/pampa_overlap.yaml` alongside `config/features.yaml`. Use
`envs/bbb-linkage.yaml` and its pinned Linux lock. Resolve `ROOT` to
`$DATA/BBB_permeability/phase6-pampa-overlap-v1`; `PAMPA` and `PHASE2` are its
sibling frozen snapshots named by the settings. Both rules take `params.settings`
from `config["pampa_overlap"]`, `params.snapshot=ROOT` and a normal Snakemake
`log:`. Name the rules `fetch_pampa_overlap_identities` and `pampa_overlap_gate`
for the commands below.

| Rule | Script | Named input → path | Named output → path |
|---|---|---|---|
| `fetch_pampa_overlap_identities` | `../scripts/acquisition/fetch_overlap_identities.py` | `assay` → `PAMPA/raw/assay.csv`; `phase2_manifest` → `PHASE2/frozen_source_manifest.tsv` | `receipt` → `ROOT/identity_receipt.json` |
| `pampa_overlap_gate` | `../scripts/cheminformatics/pampa_overlap_gate.py` | `assay` as above; `receipt` from acquisition; `legacy_links` → `PAMPA/links.tsv`; `legacy_linkage`, `legacy_coverage` → `results/pampa_{linkage,coverage}.tsv`; `development`, `holdout` → `PHASE2/validation/{development,holdout_ids}.tsv`; `index`, `membership` → `PHASE2/features/{row_index,cohort_membership}.tsv`; `compounds` → `data/compounds.tsv`; `FS01`, `FS04`, `FS05`, `FS07` → corresponding `PHASE2/features/*.npy`; `features_settings` → `config/features.yaml`; `linkage_lock` → `envs/bbb-linkage.linux-64.pin.txt` | `gate` → `ROOT/overlap_gate.tsv`; `candidates` → `ROOT/pending_review_candidates.tsv`; `qc` → `ROOT/overlap_qc.tsv`; `manifest` → `ROOT/gate_manifest.json` |

The gate additionally takes `params.features=config["features"]`. Declare
the common acquisition modules and the reused grouping and feature scripts
as code dependencies as appropriate. Use frozen paths as workflow inputs
for all prior outputs so the new target cannot schedule a rebuild of an
earlier phase. The receipt binds `ROOT/identity_manifest.json`; the immutable
manifest and response cache are kept outside Snakemake output cleanup. The
new rules can be invoked explicitly, without adding them to the default target.
The `onstart` guard rejects any execution plan combining either new rule with
any other rule, including the default aggregate target. A missing or outdated
historical artifact must be restored and cannot be rebuilt by this audit.

From `BBB_permeability/`, after integration:

```sh
snakemake -n --use-conda --cores 1 pampa_overlap_gate
PHASE6_ACQUIRE_OVERLAP=phase6-pampa-overlap-v1 \
  snakemake --use-conda --cores 1 \
  --allowed-rules fetch_pampa_overlap_identities pampa_overlap_gate -- pampa_overlap_gate
env -u PHASE6_ACQUIRE_OVERLAP \
  snakemake --use-conda --cores 1 --forcerun fetch_pampa_overlap_identities \
  --allowed-rules fetch_pampa_overlap_identities -- fetch_pampa_overlap_identities
```

From the repository root, run synthetic checks in `bbb-linkage`:

```sh
conda run -n bbb-linkage python -B scripts/cheminformatics/test_pampa_overlap_gate.py
```

## Identity acquisition and masking

The assay parser projects precisely result tag, SID, CID and depositor
SMILES from the frozen CSV. It checks 438 unique tags and SIDs and 437
distinct positive CIDs. Neither the acquisition nor the gate selects,
logs or writes outcome columns. `holdout_ids.tsv` supplies only identifiers;
the development manifest is projected to ID and row offset. Strict
membership, the feature index and the four frozen matrices supply the
reference without loading a fitted estimator.

Reuse 68 CIDs from the SHA-256-verified Phase 2 PubChem cache and fetch
only the remaining 369 from PubChem PUG REST compound properties
(`InChI`, `InChIKey`, stereo-aware `SMILES`). No assay or SID endpoint
is contacted. Request at most eight batches of 50 CIDs, with at most three
attempts per batch and 0.5 seconds minimum spacing. Check that each response
contains the exact requested CID set before caching it. Archive raw UTF-8 JSON
and the exact URL, retrieval timestamp, HTTP metadata and payload digest
under `ROOT/raw/`. Freeze a manifest of all CID identities and response
digests; once it exists, replay cannot use the network. Replay also fails
on missing bytes, changed hashes, or a different CID inventory. Before a
manifest exists, a rerun with the explicit acquisition variable can continue
from validated response envelopes. If the endpoint returns missing or
redirected identities rather than the requested set, close the gate and
report the acquisition discrepancy for review.

Confirm a SID only when its deposited graph, computed standard InChI
and full InChIKey agree with the CID identity and with the independently
recomputed PubChem properties. Keep the deposited form. For discordant
but usable PubChem graphs, include the alternate form as a separate node
connected by CID solely for protection, and quarantine the affected component.
Do not repair stereo or select a preferred experimental form. A confirmed
multicomponent deposit remains blocked at SID level pending a scientific
decision; its whole graph and existing largest-fragment grouping still
participate in protection. No extra charge normalization is inferred.

## Structural relations and fail-closed rules

Verify original Phase 3 grouping fields and all strict FS01, FS04, FS05
and FS07 vectors against the frozen tables. The comparison uses exact
numeric equality, including signed zero equivalence. Apply the original
largest-organic-fragment and stereo removal rules for parent groups and
nonempty Murcko scaffolds. Repeat tautomer enumeration on all assay forms
and strict reference structures, symmetrically, with at most **4,096 tautomers**
and **4,096 transforms** per graph. An incomplete enumeration has no canonical
tautomer key. No split identities or frozen data are replaced.

Build connected components over the 1,832 development and 459 holdout
references plus the assay SIDs and their usable discordant CID forms.
Relations are equal CID, exact canonical stereographic SMILES, standard
InChI, full InChIKey, InChIKey connectivity, non-stereo parent, completed
tautomer parent, nonempty scaffold, frozen related-form group and vector
equality in any individual representation. SIDs sharing a CID stay
connected even when one form is incomplete. Missing keys never match.
The frozen related-form values already account for the existing feature
index grouping. Non-strict structures are not added as new bridge nodes.

Block entire components touching the holdout or containing unresolved assay
identity or tautomer processing. If either frozen reference partition has
incomplete tautomer processing, leave the whole candidate file empty:
an unresolved development reference could also bridge an assay component
to the holdout. An input hash, coverage, or frozen parity failure aborts
without a valid gate manifest. This criterion does not establish study
independence, new endpoint eligibility or a modeling population.

## Outputs and review

- `identity_manifest.json` and `identity_receipt.json`: full CID identity
  evidence and provenance plus the digest-bound receipt. Local only.
- `overlap_gate.tsv`: one row per deposited result tag/SID/CID, identity
  source and status, multicomponent flag, tautomer status, legacy-exact flag,
  stable component ID, development/holdout flags, direct holdout relation types,
  disposition and reason codes. Local only.
- `pending_review_candidates.tsv`: `result_tag`, `sid`, `cid`; a header-only
  file if structurally blocked globally. This is never an outcome allowlist.
- `overlap_qc.tsv`: `metric`, `detail`, `count`; aggregate identity counts.
- `gate_manifest.json`: input/output digests, bounds, package versions,
  denominators, review state and outcome-access prohibition; written last.

The accepted 28-match audit remains separate. A reviewer should verify cache
and response bytes, strict matrix/grouping parity, duplicate-CID handling,
transitive paths, empty keys, reasons for unavailable tautomer protection
and offline replay. A subsequent outcome reader requires separate reviewed
approval and an approved hash-bound identity mask. Compound-level records
remain local while redistribution terms are unresolved.

### Identity-only preflight

The frozen inputs passed preflight with RDKit 2026.09.3: 438 SIDs, 437 CIDs,
68 reusable cache identities and 369 missing CID confirmations. The Phase 3
grouping metadata and all four vectors matched for all 2,291 strict reference
structures. With the new symmetric bounds, **9 development and 4 holdout
enumerations are still incomplete**. The candidate file must therefore remain
empty when the full gate runs with these bounds. This preflight did not
acquire the missing CID properties or produce an integrated gate result.

### Integrated execution — December 21, 2026

The restricted two-rule workflow completed successfully. All 438 deposited
structures were confirmed against 437 CID identities: 68 cached CIDs (69 SIDs)
and 369 newly acquired CIDs. Fifteen SIDs remain holdout-connected, with no
accepted legacy exact match in those components. Six assay SIDs, nine development
structures and four holdout structures have incomplete tautomer enumeration.
Thirty-two assay SIDs are multicomponent deposits.

All 438 SIDs are blocked under the approved conservative policy. The candidate
file is header-only and `outcome_access` remains false. Output hashes match the
gate manifest. Offline acquisition replay passed; both the explicit gate target
and the default workflow subsequently reported no pending jobs. Eight synthetic
checks passed. Independent review of code and completed artifacts passed,
including the isolation correction below.
No additional assay outcomes were read.

### Independent review and isolation correction

The independent reviewer verified all 16 frozen input hashes, seven code hashes,
three output hashes, receipt/manifest links, 1,771 historical cache envelopes
and eight new response envelopes. The reviewer reproduced identity confirmation,
strict feature parity and the 15 holdout-connected SIDs, and confirmed that the
historical audit and frozen estimator hash were unchanged. The reviewer did not
repeat reference tautomer enumeration or deserialize the estimator.

The review identified a workflow isolation blocker: existence checks alone do
not prevent Snakemake from scheduling historical producers. The orchestrator
added the standalone-plan guard described above and restricted the reproduction
commands. Executing the actual hook body with synthetic job plans rejected all
86 combinations of a new rule with a historical rule and accepted the three
identity-only plans. The gate dry run remained a no-op. The independent reviewer
confirmed the correction with 129 mixed-plan rejection checks and three accepted
identity-only plans. The orchestrator accepted the identity-only gate review on
December 21, 2026.

The original execution manifest is preserved with `review_status: pending`;
this document records the subsequent review rather than rewriting the execution
evidence. Review acceptance does not release any outcomes: zero candidates and
`outcome_access: false` remain in force. No new MLflow run was created for this
gate; its evidence consists of the separate local snapshot and this review record.

The gate verifies the receipt-bound identity manifest; full response-envelope
integrity is checked by offline acquisition replay rather than repeated by the
gate itself. The reviewer checked the response envelopes independently. This
division is not a blocker for the present snapshot.
