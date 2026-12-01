import copy, json, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import status_tool as t

NOW = datetime.fromisoformat("2026-11-29T07:43:00+07:00")
RUN = t.load(ROOT / "contoh/run.json")
MS = [t.load(p) for p in sorted((ROOT / "contoh/manifests").glob("*.json"))]


def approved(**extra):
    m = {"id": "x", "title": "X", "stage": "publisher", "status": "approved",
         "updated_at": "2026-11-29T07:00:00+07:00", "video": {"file_id": "f", "sha256": "abc"},
         "approval": {"decision": "approved", "file_id": "f", "sha256": "abc",
                      "decided_at": "2026-11-29T06:00:00+07:00", "decided_by": "pemilik"}}
    m.update(extra)
    return m


class T(unittest.TestCase):
    def bad(self, manifests, run=RUN):
        with self.assertRaises(t.Invalid):
            t.build(manifests, run, NOW)

    def test_contoh_valid(self):
        t.validate(t.load(ROOT / "status.example.json"), NOW)

    def test_build(self):
        s = t.build(MS, RUN, NOW)
        self.assertEqual(len(s["services"]), 16)
        self.assertEqual(s["services"]["cerebras"]["state"], "unknown")
        self.assertEqual(s["videos"][0]["status"], "waiting")
        self.assertEqual(s["agents"]["arsip"]["note"], "1 video menunggu review")
        self.assertNotIn("sha256", json.dumps(s))

    def test_status_hanya_memuat_bidang_tampilan(self):
        snap = t.build(MS, RUN, NOW)
        for video in snap["videos"]:
            self.assertTrue(set(video).issubset({"id", "title", "stage", "status", "note", "updated_at", "url"}))
            self.assertNotIn("file_id", video)
            self.assertNotIn("youtube_id", video)
            self.assertNotIn("approval", video)
            self.assertNotIn("sha256", video)
        serialized = json.dumps(snap)
        self.assertNotIn("sha256", serialized)
        self.assertNotIn("file_id", serialized)

    def test_persetujuan(self):
        t.build([approved()], RUN, NOW)
        self.bad([approved(approval={})])
        self.bad([approved(status="ok", approval={})])
        self.bad([approved(video={"file_id": "f", "sha256": "BERUBAH"})])
        self.bad([approved(status="published", stage="analis")])
        self.bad([approved(stage="editor")])

    def test_tolak_butuh_alasan(self):
        m = approved(stage="ceo", status="rejected")
        m["approval"]["decision"] = "rejected"
        self.bad([m])
        m["approval"]["reason"] = "fakta belum jelas"
        t.build([m], RUN, NOW)

    def test_ganda(self):
        self.bad([approved(), approved()])
        a = approved(status="published", youtube_id="y")
        self.bad([a, dict(a, id="z")])

    def test_batas_24(self):
        many = [dict(MS[0], id=f"w{i}") for i in range(30)]
        new = approved(id="baru")
        s = t.build(many + [new], RUN, NOW)
        self.assertEqual((len(s["videos"]), s["summary"]["waiting_total"]), (24, 30))

    def test_arsip_disembunyikan(self):
        self.assertEqual(t.build([approved(archived=True)], RUN, NOW)["videos"], [])

    def test_snapshot_buruk(self):
        base = t.build(MS, RUN, NOW)
        for key, val in [("schema_version", 1), ("updated_at", ""), ("updated_at", "2026-11-29T08:15:00+07:00"),
                         ("next_run_at", "2026-11-29T07:00:00+07:00"), ("services", {}), ("videos", None),
                         ("summary", {"waiting_total": 5})]:
            s = copy.deepcopy(base); s[key] = val
            with self.subTest(key=key, val=val), self.assertRaises(t.Invalid):
                t.validate(s, NOW)

    def test_tipe_aneh_tidak_crash(self):
        self.bad([approved(status=["ok"])])
        self.bad(MS, dict(RUN, services={"groq": {"state": {}}}))
        self.bad(MS, dict(RUN, services={"groq": {"state": "ok", "used": True}}))
        self.bad(MS, dict(RUN, services={"groq": {"state": "error"}}))

    def test_gagal_tidak_menimpa(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "status.json"); out.write_text("lama")
            (Path(d, "m")).mkdir(); Path(d, "m/a.json").write_text("{rusak")
            rc = t.main(["build", "--manifests", f"{d}/m", "--run", str(ROOT / "contoh/run.json"), "--out", str(out)])
            self.assertEqual((rc, out.read_text()), (1, "lama"))


if __name__ == "__main__":
    unittest.main()
