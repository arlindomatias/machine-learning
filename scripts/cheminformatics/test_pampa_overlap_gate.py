"""Synthetic checks for the identity-only assay gate and its input contracts."""

import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import numpy as np

from pampa_overlap_gate import (
    acquisition_counts, annotate_groups, confirmation, decide, duplicate_groups, phase3_method, vector_relation,
)
from fetch_overlap_identities import assay_rows, fetch_batch, validate_batch, verified_bytes


class GateTests(unittest.TestCase):
    def test_transitive_holdout_bridge_and_duplicate_cid(self):
        nodes = dict.fromkeys(("holdout", "development", "bridge", "duplicate", "free"))
        nodes = {key: {"tautomer_status": "Completed"} for key in nodes}
        rows = {
            key: dict(result_tag=key, sid=key, cid=cid, identity_status="confirmed", multicomponent=0)
            for key, cid in (("bridge", "1"), ("duplicate", "1"), ("free", "2"))
        }
        links = {
            "scaffold_id": [{"holdout", "bridge"}],
            "FS04_vector": [{"bridge", "development"}],
            "cid": [{"bridge", "duplicate"}],
        }
        gate, candidates, closed_holdout, closed_development = decide(
            rows, nodes, {"development"}, {"holdout"}, links,
        )
        self.assertFalse(closed_holdout or closed_development)
        self.assertEqual([row["sid"] for row in candidates], ["free"])
        by_sid = {row["sid"]: row for row in gate}
        self.assertEqual(by_sid["bridge"]["direct_holdout_relations"], "scaffold_id")
        self.assertEqual(by_sid["duplicate"]["direct_holdout_relations"], "")
        self.assertEqual(by_sid["duplicate"]["component_id"], by_sid["bridge"]["component_id"])
        self.assertEqual(by_sid["duplicate"]["holdout_connected"], 1)
        self.assertEqual(by_sid["duplicate"]["development_connected"], 1)

    def test_empty_scaffold_and_numeric_zero(self):
        self.assertEqual(duplicate_groups(("a", "b"), ("", "")), [])
        self.assertEqual(duplicate_groups(("a", "b"), (0, 0)), [{"a", "b"}])
        grouping = phase3_method("build_feature_cohorts.py", "group_structures")
        form = {"row_index": "1", "isomeric_smiles": "CC", "connectivity": "synthetic"}
        result = annotate_groups({"a": form}, grouping, dict(max_tautomers=10, max_tautomer_transforms=10))
        self.assertEqual(result["a"]["scaffold_id"], "")
        self.assertEqual(result["a"]["tautomer_status"], "Completed")

    def test_discordance_and_variant_edges(self):
        deposited = ("graph-a", "inchi-a", "key-a")
        published = ("graph-b", "inchi-b", "key-b")
        self.assertEqual(confirmation(deposited, published, published[1:]), "discordant_deposit_pubchem")
        self.assertEqual(confirmation(deposited, deposited, published[1:]), "inconsistent_pubchem")
        self.assertEqual(confirmation(None, published, published[1:]), "unresolved_deposit")
        self.assertEqual(confirmation(deposited, None, ("", "")), "unresolved_pubchem")
        nodes = {node: {"tautomer_status": "Completed"} for node in ("sid", "cid", "holdout")}
        rows = {"sid": dict(result_tag="1", sid="1", cid="1",
                            identity_status="discordant_deposit_pubchem", multicomponent=0)}
        links = {"cid": [{"sid", "cid"}], "parent_id": [{"cid", "holdout"}]}
        gate, candidates, *_ = decide(rows, nodes, set(), {"holdout"}, links)
        self.assertFalse(candidates)
        self.assertEqual(gate[0]["reasons"], "holdout_component;unresolved_assay_component")

    def test_incomplete_reference_or_assay_closes_access(self):
        rows = {"sid": dict(result_tag="1", sid="1", cid="1", identity_status="confirmed", multicomponent=0)}
        for incomplete, reason in (
            ("holdout", "incomplete_holdout_tautomers"), ("development", "incomplete_development_tautomers"),
            ("sid", "unresolved_assay_component"),
        ):
            with self.subTest(incomplete=incomplete):
                nodes = {node: {"tautomer_status": "Completed"} for node in ("sid", "holdout", "development")}
                nodes[incomplete]["tautomer_status"] = "MaxTransformsReached"
                gate, candidates, *_ = decide(rows, nodes, {"development"}, {"holdout"}, {})
                self.assertFalse(candidates)
                self.assertIn(reason, gate[0]["reasons"])

    def test_assay_projection_digest_and_coverage(self):
        content = (
            b"PUBCHEM_RESULT_TAG,PUBCHEM_SID,PUBCHEM_CID,PUBCHEM_EXT_DATASOURCE_SMILES,IGNORED\n"
            b"1,10,100,CC,synthetic\n2,20,100,CC,synthetic\n"
        )
        digest = sha256(content).hexdigest()
        settings = {"expected_sids": 2, "expected_cids": 1, "hashes": {"assay": digest}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assay.csv"
            path.write_bytes(content)
            self.assertEqual(assay_rows(path, settings), [("1", "10", "100", "CC"), ("2", "20", "100", "CC")])
            with self.assertRaisesRegex(ValueError, "coverage"):
                assay_rows(path, dict(settings, expected_cids=2))
            path.write_bytes(content + b"\n")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verified_bytes(path, digest)

    def test_cid_response_and_manifest_coverage(self):
        with self.assertRaisesRegex(ValueError, "coverage"):
            validate_batch([{"CID": 1}], ["1", "2"])
        with self.assertRaisesRegex(ValueError, "coverage"):
            validate_batch([{"CID": 2}], ["1"])
        receipt = {"cached_cids": 0, "new_cids": 1}
        entries = {"1": {"origin": "pampa_overlap", "identity": {"CID": 1}, "responses": [{}]}}
        settings = {"expected_cached_cids": 0, "expected_new_cids": 1}
        acquisition_counts(receipt, entries, {"1"}, settings)
        with self.assertRaisesRegex(ValueError, "coverage"):
            acquisition_counts(receipt, entries, {"1", "2"}, settings)

    def test_exact_vector_parity_and_nonfinite_rejection(self):
        frozen = np.array([[1.0, -0.0], [0.0, 2.0]])
        fresh = np.array([[1.0, 0.0], [1.0, -0.0]])
        groups = vector_relation(frozen, fresh, [0], 2)
        self.assertEqual(groups[0], groups[1])
        with self.assertRaisesRegex(ValueError, "frozen matrix"):
            vector_relation(frozen, fresh, [1], 2)
        fresh[1, 0] = np.nan
        with self.assertRaisesRegex(ValueError, "frozen matrix"):
            vector_relation(frozen, fresh, [0], 2)

    def test_immutable_fetch_batch_offline_replay(self):
        settings = {"base": "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound"}
        body = b'{"PropertyTable":{"Properties":[{"CID":1,"SMILES":"CC"}]}}'

        def response(url, _):
            return body, {"url": url, "status": 200, "retrieved_at": "synthetic",
                          "content_type": "application/json", "bytes": len(body),
                          "sha256": sha256(body).hexdigest()}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("fetch_overlap_identities.download", side_effect=response) as acquisition:
                initial = fetch_batch(root, settings, ["1"], True)
                replay = fetch_batch(root, settings, ["1"], False)
                self.assertEqual(initial, replay)
                with self.assertRaises(FileNotFoundError):
                    fetch_batch(root, settings, ["2"], False)
                path, = (root / "raw").glob("*.json")
                path.write_bytes(path.read_bytes().replace(b"CC", b"CN"))
                with self.assertRaisesRegex(ValueError, "metadata"):
                    fetch_batch(root, settings, ["1"], False)
                acquisition.assert_called_once()


if __name__ == "__main__":
    unittest.main()
