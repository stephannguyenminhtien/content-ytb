"""Ngoại lệ anh 19/12: 'Toàn bộ nguồn là Wikipedia' chỉ cảnh báo khi settings bật; các luật khác vẫn chặn.
Run:  python -m unittest tests.test_ngoai_le_wikipedia -v
"""
import copy
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import common, eeat_check  # noqa: E402

THAT = common.load_settings()
SCRIPT = {"segments": [{"narration": " ".join(["word"] * 1300), "nlp_techniques": ["a", "b", "c", "d"]}],
          "title": "Bangkok", "thumbnail_text": "Skip this",
          "facts": [{"source_url": f"https://en.wikipedia.org/wiki/T{i}"} for i in range(6)]}
KENH = {"long_minutes": [8, 15], "nlp_focus": []}
NC = {"notes": " ".join(f["source_url"] for f in SCRIPT["facts"]), "sources": []}


def chay(gia_tri):
    s = copy.deepcopy(THAT)
    if gia_tri is None:
        s.pop("kiem_tra", None)
    else:
        s["kiem_tra"] = {"nguon_toan_wikipedia": gia_tri}
    with mock.patch.object(eeat_check, "load_settings", lambda: s):
        return eeat_check.check(copy.deepcopy(SCRIPT), KENH, "en", NC)


class TestNgoaiLe(unittest.TestCase):
    def test_cau_hinh_that_dang_canh_bao(self):
        self.assertEqual((THAT.get("kiem_tra") or {}).get("nguon_toan_wikipedia"), "canh_bao")

    def test_canh_bao_khong_chan(self):
        r = chay("canh_bao")
        self.assertNotEqual(r["status"], "FAIL", r)
        self.assertTrue(any("Wikipedia" in w for w in r["warnings"]))

    def test_chan_nhu_cu(self):
        for v in ("chan", None):
            r = chay(v)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("Toàn bộ nguồn là Wikipedia", r["issues"])

    def test_luat_khac_van_chan(self):
        s = copy.deepcopy(SCRIPT)
        s["facts"] = s["facts"][:2]
        with mock.patch.object(eeat_check, "load_settings", lambda: {**THAT, "kiem_tra": {"nguon_toan_wikipedia": "canh_bao"}}):
            r = eeat_check.check(s, KENH, "en", NC)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("Quá ít dữ kiện" in i for i in r["issues"]))


if __name__ == "__main__":
    unittest.main()
