"""Offline checks for the writer ↔ tri-tue link (no NAS, no model, never touches live data).

1. studio.tri_tue picks the channel's hint file, falls back to the shared one, returns nothing when absent or disabled,
   trims long hints at a line end, and gives up after the time limit when the NAS hangs.
2. tools/day_chuyen.write_script appends the lessons to the script prompt, and still writes when reading them fails.
Run:  python -m unittest tests.test_tri_tue -v
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from studio import tri_tue  # noqa: E402


class TestDocGoiY(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.goc = Path(self.tmp.name)
        (self.goc / "goi-y-writer.txt").write_text("Bài học chung\n- chung 1\n", encoding="utf-8")
        (self.goc / "goi-y-writer-hidden-sea.txt").write_text("Gợi ý hidden-sea\n- riêng 1\n", encoding="utf-8")
        os.environ.pop("TRI_TUE_TAT", None)

    def tearDown(self):
        self.tmp.cleanup()

    def test_uu_tien_tep_rieng_cua_kenh(self):
        v, ten = tri_tue.goi_y_writer("hidden-sea", goc=self.goc)
        self.assertEqual(ten, "goi-y-writer-hidden-sea.txt")
        self.assertIn("riêng 1", v)

    def test_kenh_chua_co_tep_thi_dung_tep_chung(self):
        v, ten = tri_tue.goi_y_writer("worth-it", goc=self.goc)
        self.assertEqual(ten, "goi-y-writer.txt")
        self.assertIn("chung 1", v)

    def test_ten_kenh_la_khong_thoat_khoi_thu_muc(self):
        _, ten = tri_tue.goi_y_writer("../../etc/passwd", goc=self.goc)
        self.assertEqual(ten, "goi-y-writer.txt")

    def test_khong_co_tep_tra_rong(self):
        with tempfile.TemporaryDirectory() as rong:
            self.assertEqual(tri_tue.goi_y_writer("hidden-sea", goc=Path(rong)), ("", ""))
        self.assertEqual(tri_tue.goi_y_writer("x", goc=self.goc / "khong-ton-tai"), ("", ""))

    def test_tat_bang_bien_moi_truong(self):
        with mock.patch.dict(os.environ, {"TRI_TUE_TAT": "1"}):
            self.assertEqual(tri_tue.khoi_nhan("hidden-sea", goc=self.goc), ("", ""))

    def test_cat_o_cuoi_dong(self):
        (self.goc / "goi-y-writer.txt").write_text("\n".join(f"- dòng {i} " + "x" * 40 for i in range(100)), encoding="utf-8")
        v, _ = tri_tue.goi_y_writer("", goc=self.goc, gioi_han=300)
        self.assertLessEqual(len(v), 300)
        self.assertTrue(v.endswith("x"))

    def test_nas_treo_thi_bo_qua_dung_han(self):
        cham = lambda *a, **k: time.sleep(5)  # noqa: E731
        with mock.patch.object(Path, "is_file", cham):
            t0 = time.monotonic()
            self.assertEqual(tri_tue.goi_y_writer("hidden-sea", goc=self.goc, giay=0.3), ("", ""))
            self.assertLess(time.monotonic() - t0, 2)

    def test_khoi_nhan_co_dau_muc(self):
        v, ten = tri_tue.khoi_nhan("hidden-sea", goc=self.goc)
        self.assertIn("LESSONS LEARNED", v)
        self.assertIn("riêng 1", v)


class TestNoiDoiViet(unittest.TestCase):
    TOPIC = {"id": "t-1", "channel": "hidden-sea", "place": "Hoi An", "angle": "a", "channel_style": "s"}

    def _chay(self, khoi):
        import day_chuyen
        da_gui = {}

        def gia_ask(model, system, user, schema, n):
            da_gui["user"] = user
            return {"ok": True}
        with mock.patch.object(day_chuyen.ai_gemini, "ask_json", gia_ask), \
             mock.patch.object(day_chuyen.ai_gemini, "local_only", lambda: False), \
             mock.patch.object(day_chuyen, "log", lambda *a, **k: None), \
             mock.patch.object(tri_tue, "khoi_nhan", khoi):
            kq = day_chuyen.write_script(self.TOPIC, "notes", [{"url": "https://a"}])
        return kq, da_gui["user"]

    def test_bai_hoc_vao_loi_nhan(self):
        kq, user = self._chay(lambda kenh: ("\n\nLESSONS LEARNED ...\n- bài học " + kenh, "goi-y-writer-hidden-sea.txt"))
        self.assertEqual(kq, {"ok": True})
        self.assertIn("bài học hidden-sea", user)

    def test_loi_doc_bai_hoc_van_viet(self):
        def hong(kenh):
            raise RuntimeError("NAS hỏng")
        kq, user = self._chay(hong)
        self.assertEqual(kq, {"ok": True})
        self.assertNotIn("LESSONS LEARNED", user)


if __name__ == "__main__":
    unittest.main()
