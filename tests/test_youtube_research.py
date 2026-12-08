import json
import unittest
from unittest.mock import patch

from pipeline.youtube_research import (
    YouTubeResearchError,
    google_trends_explore_url,
    parse_google_trends_csv,
    search_public_videos,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class YouTubeResearchTests(unittest.TestCase):
    def test_public_search_enriches_video_statistics(self):
        responses = [
            {"items": [
                {"id": {"videoId": "abc123"}, "snippet": {
                    "title": "Tips parenting", "channelTitle": "Channel A",
                    "publishedAt": "2026-12-01T00:00:00Z", "description": "Video publik"
                }}
            ]},
            {"items": [{"id": "abc123", "statistics": {
                "viewCount": "1200", "likeCount": "50", "commentCount": "8"
            }}]},
        ]
        calls = []

        def opener(request, timeout=0):
            calls.append((request.full_url, timeout))
            return FakeResponse(responses.pop(0))

        result = search_public_videos("parenting anak", api_key="test-key", opener=opener)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["views"], 1200)
        self.assertEqual(result[0]["likes"], 50)
        self.assertEqual(len(calls), 2)
        self.assertIn("type=video", calls[0][0])

    def test_missing_api_key_fails_before_network(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(YouTubeResearchError):
                search_public_videos("parenting")

    def test_search_bounds_are_enforced(self):
        with self.assertRaises(ValueError):
            search_public_videos("parenting", max_results=50)

    def test_empty_query_is_rejected(self):
        with self.assertRaises(ValueError):
            search_public_videos(" ")

    def test_trends_url_is_free_web_destination(self):
        url = google_trends_explore_url("parenting anak")
        self.assertIn("trends.google.com/trends/explore", url)
        self.assertIn("geo=ID", url)

    def test_trends_csv_parser(self):
        rows = parse_google_trends_csv("Week,parenting\n2026-12-01,75\n")
        self.assertEqual(rows, [{"period": "2026-12-01", "interest": "75"}])


if __name__ == "__main__":
    unittest.main()
