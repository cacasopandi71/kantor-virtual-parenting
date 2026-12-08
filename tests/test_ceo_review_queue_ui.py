import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CEOReviewQueueUITests(unittest.TestCase):
    def test_dashboard_exposes_explicit_video_selector(self):
        source = (ROOT / "private" / "ceo-dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="reviewQueue"', source)
        self.assertIn('id="rqList"', source)
        self.assertIn('Pilih & Tinjau', source)
        self.assertIn('#rvb{position:fixed;z-index:18', source)
        self.assertIn('b.textContent="Pilih & Tinjau ("+n+")"', source)
        self.assertIn('function openReviewQueue()', source)
        self.assertIn('function selectReviewVideo(id)', source)

    def test_selector_uses_live_review_items_and_exact_content_id(self):
        source = (ROOT / "private" / "ceo-dashboard.html").read_text(encoding="utf-8")
        self.assertIn('everLive?VIDS.filter(isReview):[]', source)
        self.assertIn('const isReview=v=>v.status==="waiting"&&v.stage==="ceo"', source)
        self.assertIn('const isPublisherPending=v=>v.status==="approved"&&v.stage==="publisher"', source)
        self.assertIn('function nReview(){return VIDS.filter(isReview).length}', source)
        self.assertIn('const wait=isReview(v)||isPublisherPending(v)', source)
        self.assertNotIn('Math.max(waitTotal', source)
        self.assertIn('selectReviewVideo(v.id)', source)
        self.assertIn('showVideo(id)', source)

    def test_opening_selector_does_not_auto_approve_or_upload(self):
        source = (ROOT / "private" / "ceo-dashboard.html").read_text(encoding="utf-8")
        start = source.index('function selectReviewVideo(id)')
        end = source.index('function updVideos', start)
        handler = source[start:end]
        self.assertNotIn('/api/ceo-approve', handler)
        self.assertNotIn('addApprovalButton', handler)


if __name__ == "__main__":
    unittest.main()
