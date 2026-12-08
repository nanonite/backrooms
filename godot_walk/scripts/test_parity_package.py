"""GPU-free tests for #373's operator walk package assembly."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parity_package import (
    canonical_sha256,
    package_document,
    traversal_facts,
)

SAMPLE_LOG = """
== as_built: the corridor as authored
    route_outbound: 10 legs, 8.47 m, floor support 100.0%, max step 0.067 m
    boundary_out: 9 legs, 15.26 m, floor support 100.0%, max step 0.067 m
    SKIP [probe opening]: no face within the 2.0 m probe ray is wide enough
    probe column: ran 1.33 m, stopped 0.031 m from the planned face at [-3.589141, -2.007978] (tolerance 0.15 m)
    probe wall: ran 1.25 m, stopped 0.012 m from the planned face at [5.610859, 3.402022] (tolerance 0.15 m)

== missing_collision: the collision mesh is removed entirely
    probe wall: ran 10.001 m, stopped 8.739 m from the planned face at [5.610859, 3.402022] (tolerance 0.15 m)

OK: traversal verified -- route both directions, blocking, corners, clearance, spawn and safety net all hold
"""


class TraversalFactsTests(unittest.TestCase):
    def test_reads_route_floor_support_and_pass(self) -> None:
        facts = traversal_facts(SAMPLE_LOG)
        self.assertTrue(facts["passed"])
        self.assertEqual(facts["routes"]["route_outbound"]["metres"], 8.47)
        self.assertEqual(facts["routes"]["boundary_out"]["floor_support_pct"], 100.0)

    def test_reads_probe_stops(self) -> None:
        facts = traversal_facts(SAMPLE_LOG)
        self.assertEqual([probe["name"] for probe in facts["probes"]], ["column", "wall"])
        self.assertAlmostEqual(facts["probes"][1]["stop_error_m"], 0.012)

    def test_negative_case_probes_are_not_counted_twice(self) -> None:
        facts = traversal_facts(SAMPLE_LOG)
        self.assertEqual(len(facts["probes"]), 2)
        self.assertEqual(len(facts["probe_skips"]), 1)

    def test_reads_skipped_probe_with_its_reason(self) -> None:
        facts = traversal_facts(SAMPLE_LOG)
        self.assertEqual(facts["probe_skips"][0]["name"], "opening")
        self.assertIn("no face", facts["probe_skips"][0]["reason"])

    def test_failed_log_is_not_a_pass(self) -> None:
        facts = traversal_facts("FAIL: traversal verification failed")
        self.assertFalse(facts["passed"])


class PackageDocumentTests(unittest.TestCase):
    def test_content_hash_is_stable_and_present(self) -> None:
        document = package_document(
            {"fv101": {"label": "fv101"}},
            generated_at_utc="2026-12-08T00:00:00Z",
            captures_root="captures",
            pose_record={"schema": "parity_walk_poses_v1"},
        )
        self.assertEqual(len(document["content_sha256"]), 64)
        self.assertEqual(document["package_version"], "1.0.0")
        copy = dict(document)
        del copy["content_sha256"]
        self.assertEqual(canonical_sha256(copy), document["content_sha256"])

    def test_scope_excludes_repair_and_next_issue(self) -> None:
        document = package_document(
            {},
            generated_at_utc="2026-12-08T00:00:00Z",
            captures_root="captures",
            pose_record={},
        )
        self.assertIn("no repair", document["scope"])
        self.assertIn("no #369", document["scope"])
        self.assertEqual(document["review_state"], "operator_decision_pending")

    def test_reset_is_explicit(self) -> None:
        document = package_document(
            {},
            generated_at_utc="2026-12-08T00:00:00Z",
            captures_root="captures",
            pose_record={},
        )
        self.assertIn("relaunch", document["controls"]["reset"])


if __name__ == "__main__":
    unittest.main()
