import unittest

from pipeline.footage_queries import perluas_query_visual, varian_kueri_visual


class FootageQueryTests(unittest.TestCase):
    def test_generic_scene_labels_use_compact_action_queries(self):
        expected = {
            "Cozy reading corner": "parent child reading book",
            "Child choosing book": "child choosing book bookshelf",
            "Bright book shelf": "child reading books library",
            "Parent observing child": "parent child reading together",
        }
        for source, query in expected.items():
            with self.subTest(source=source):
                self.assertEqual(perluas_query_visual(source), query)
                self.assertLessEqual(len(query), 100)

    def test_variants_are_specific_short_and_unique(self):
        for scene in (
            "Cozy reading corner",
            "Child choosing book",
            "Bright book shelf",
            "Parent observing child",
        ):
            with self.subTest(scene=scene):
                variants = varian_kueri_visual(scene)
                self.assertEqual(len(variants), 3)
                self.assertEqual(len(variants), len(set(variants)))
                self.assertTrue(all(0 < len(query) <= 100 for query in variants))

    def test_variant_terms_match_scene_action(self):
        cases = {
            "Cozy reading corner": ("parent", "child", "reading"),
            "Child choosing book": ("child", "choosing", "book"),
            "Bright book shelf": ("child", "reading", "library"),
            "Parent observing child": ("parent", "child", "reading"),
        }
        for scene, terms in cases.items():
            with self.subTest(scene=scene):
                query = " ".join(varian_kueri_visual(scene)).lower()
                for term in terms:
                    self.assertIn(term, query)

    def test_normalization_handles_case_and_punctuation(self):
        self.assertEqual(
            perluas_query_visual("  CHILD-CHOOSING BOOK!  "),
            perluas_query_visual("Child choosing book"),
        )
        self.assertEqual(
            varian_kueri_visual("CHILD-CHOOSING BOOK!"),
            varian_kueri_visual("Child choosing book"),
        )

    def test_descriptive_unknown_query_is_preserved(self):
        source = "mother helping toddler read a picture book on sofa"
        self.assertEqual(perluas_query_visual(source), source)
        self.assertEqual(varian_kueri_visual(source), (source,))

    def test_empty_query_stays_empty(self):
        self.assertEqual(perluas_query_visual("  "), "")
        self.assertEqual(varian_kueri_visual("  "), ())


if __name__ == "__main__":
    unittest.main()
