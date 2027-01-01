"""Unit tests for Pixabay semantic candidate gates; no network access required."""
import unittest

from scripts.pixabay_scene_audit import (
    partition_candidates,
    rank_candidates,
    score_candidate,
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
        hit = {"tags": "mother children storytime picture book"}
        score, matched, required_hits, groups, missing, passed = score_candidate(hit, self.spec)
        self.assertEqual(required_hits, 4)
        self.assertEqual(set(groups), {"parent", "child", "reading", "book"})
        self.assertEqual(missing, [])
        self.assertTrue(passed)

    def test_minimum_score_is_enforced(self):
        spec = dict(self.spec, min_score=999)
        result = score_candidate(
            {"tags": "mother child reading book"}, spec
        )
        self.assertFalse(result[-1])
        self.assertEqual(result[4], [])

    def test_irrelevant_candidate_is_rejected_even_if_ranked(self):
        hits = [
            {"id": 1, "tags": "palms beach ocean sunset"},
            {"id": 2, "tags": "mother child reading book storytime"},
        ]
        ranked = rank_candidates(hits, self.spec)
        accepted, rejected = partition_candidates(ranked)
        self.assertEqual([item["hit"]["id"] for item in accepted], [2])
        self.assertEqual([item["hit"]["id"] for item in rejected], [1])
        self.assertFalse(rejected[0]["passed_gate"])
        self.assertIn("parent", rejected[0]["missing_required_groups"])

    def test_no_candidate_passes_gate_signals_fallback(self):
        hits = [
            {"id": 1, "tags": "trees garden flowers"},
            {"id": 2, "tags": "sunset beach ocean"},
        ]
        accepted, rejected = partition_candidates(rank_candidates(hits, self.spec))
        fallback_required = len(accepted) == 0
        self.assertTrue(fallback_required)
        self.assertEqual(len(rejected), 2)


if __name__ == "__main__":
    unittest.main()
