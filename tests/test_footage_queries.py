import unittest

from pipeline.footage_queries import perluas_query_visual


class FootageQueryTests(unittest.TestCase):
    def test_generic_scene_labels_become_actionable_queries(self):
        cases = {
            "Cozy reading corner": ("parent", "young child", "reading", "picture book"),
            "Child choosing book": ("child", "selecting", "picture book", "bookshelf"),
            "Bright book shelf": ("colorful", "child-friendly", "reading nook", "read"),
            "Parent observing child": ("parent", "sitting beside", "young child", "read"),
        }
        for source, required_terms in cases.items():
            with self.subTest(source=source):
                query = perluas_query_visual(source).lower()
                for term in required_terms:
                    self.assertIn(term, query)

    def test_normalization_handles_case_and_punctuation(self):
        self.assertEqual(
            perluas_query_visual("  CHILD-CHOOSING BOOK!  "),
            perluas_query_visual("Child choosing book"),
        )

    def test_descriptive_unknown_query_is_preserved(self):
        source = "mother helping toddler read a picture book on sofa"
        self.assertEqual(perluas_query_visual(source), source)

    def test_empty_query_stays_empty(self):
        self.assertEqual(perluas_query_visual("  "), "")


if __name__ == "__main__":
    unittest.main()
