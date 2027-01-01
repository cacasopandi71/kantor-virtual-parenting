"""Unit tests for Pixabay semantic candidate gates; no network access required."""
import unittest

from scripts.pixabay_scene_audit import (
    has_required_shelf_visual_evidence, partition_candidates, rank_candidates, score_candidate,
)


class PixabaySemanticGateTests(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "queries": ["mother child reading book"],
            "required_groups": {
                "parent": {"parent", "mother", "father", "adult"},
                "child": {"child", "kid", "kids", "children"},
                "reading": {"reading", "read", "storytime"},
                "book": {"book", "books", "storybook"},
            },
            "weights": {
                "parent": 2, "mother": 2, "father": 2, "child": 2,
                "reading": 3, "read": 2, "book": 2, "storytime": 2,
            },
            "min_score": 12,
        }

    def test_synonyms_satisfy_required_concept_groups(self):
        result = score_candidate({"tags": "mother children storytime picture book"}, self.spec)
        self.assertEqual(result[2], 4)
        self.assertEqual(set(result[3]), {"parent", "child", "reading", "book"})
        self.assertEqual(result[4], [])
        self.assertTrue(result[5])

    def test_minimum_score_is_enforced(self):
        spec = dict(self.spec, min_score=999)
        result = score_candidate({"tags": "mother child reading book"}, spec)
        self.assertFalse(result[5])
        self.assertEqual(result[4], [])

    def test_irrelevant_candidate_is_rejected(self):
        hits = [
            {"id": 1, "tags": "palms beach ocean sunset"},
            {"id": 2, "tags": "mother child reading book storytime"},
        ]
        accepted, rejected = partition_candidates(rank_candidates(hits, self.spec))
        self.assertEqual([item["hit"]["id"] for item in accepted], [2])
        self.assertEqual([item["hit"]["id"] for item in rejected], [1])
        self.assertFalse(rejected[0]["passed_gate"])
        self.assertIn("parent", rejected[0]["missing_required_groups"])

    def test_shelf_visual_evidence_requires_exact_candidate_and_frame(self):
        evidence = {
            "candidate_id": "122232",
            "verified": True,
            "frame_timestamp": "00:00:02.000",
            "observed_cues": [
                "multiple_book_spines",
                "repeated_horizontal_shelf_lines",
            ],
        }
        self.assertTrue(has_required_shelf_visual_evidence(
            "122232", evidence, "122232", "00:00:02.000"
        ))
        self.assertFalse(has_required_shelf_visual_evidence(
            "243610", evidence, "122232", "00:00:02.000"
        ))
        self.assertFalse(has_required_shelf_visual_evidence(
            "122232", evidence, "122232", "00:00:04.000"
        ))

    def test_shelf_visual_evidence_rejects_incomplete_visual_cues(self):
        evidence = {
            "candidate_id": "122232",
            "verified": True,
            "frame_timestamp": "00:00:02.000",
            "observed_cues": ["multiple_book_spines"],
        }
        self.assertFalse(has_required_shelf_visual_evidence(
            "122232", evidence, "122232", "00:00:02.000"
        ))

    def test_shelf_visual_evidence_rejects_missing_manifest(self):
        self.assertFalse(has_required_shelf_visual_evidence(
            "122232", None, "122232", "00:00:02.000"
        ))

    def test_empty_accepted_set_requires_fallback(self):
        hits = [
            {"id": 1, "tags": "trees garden flowers"},
            {"id": 2, "tags": "sunset beach ocean"},
        ]
        accepted, rejected = partition_candidates(rank_candidates(hits, self.spec))
        fallback_required = not accepted
        self.assertTrue(fallback_required)
        self.assertEqual(len(rejected), 2)


if __name__ == "__main__":
    unittest.main()
