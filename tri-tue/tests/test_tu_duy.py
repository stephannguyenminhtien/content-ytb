"""Kiểm thử spec 002-tu-duy-noi-dung (tư duy: đề tài, storyboard, bị loại, hồ sơ kênh, nối)."""
import json
import tempfile
import unittest
from pathlib import Path

from tritue.cau_hinh import MAC_DINH
from tritue.cli import chay_hoc
from tritue.hoc import hop_nhat
from tritue.nguon_mo_rong import KetQuaMoRong, thu_thap_mo_rong
from tritue.noi import dich_noi, kiem_dich, noi
from tritue.tu_duy import ho_so_kenh, luat_de_tai, luat_dinh_dang, luat_storyboard, nhom_bi_loai, sinh_tu_duy
from tritue.xuat_tu_duy import tao_goi_y_kenh, xuat_tu_duy

from test_tritue import tao_du_lieu


def de_tai(id_, kenh, trang_thai, clips=None, people=None, place="P", angle="A"):
    d = {"id": id_, "channel": kenh, "place": place, "angle": angle, "trang_thai": trang_thai}
    if clips is not None:
        d["canh"] = {"place": place, "clips": clips, "people": people if people is not None else clips // 2, "ok": True}
    return d


def tao_mo_rong(goc: Path) -> None:
    dl = goc / "06_DU_LIEU"
    dl.mkdir(parents=True, exist_ok=True)
    (dl / "de-tai.json").write_text(json.dumps([
        de_tai("wi-a", "worth-it", "da-viet", 40, place="Rome", angle="Is Rome worth it"),
        de_tai("wi-b", "worth-it", "fail-storyboard", 10, place="Oslo"),
        de_tai("byv-c", "before-you-visit", "cho"),
    ]), encoding="utf-8")
    for slug, status, people, fails in (("wi-x-en", "PASS", 0.65, []), ("byv-y-en", "FAIL", 0.2, ["people share low"])):
        d = dl / "storyboard" / slug
        d.mkdir(parents=True)
        (d / "storyboard.json").write_text(json.dumps({
            "status": status, "fails": fails, "minutes": 8.5, "video_share": 0.95, "people_share": people,
        }), encoding="utf-8")
    bl = dl / "kich-ban-nap" / "bi-loai"
    bl.mkdir(parents=True)
    (bl / "1_wi-z.json").write_text("{}", encoding="utf-8")
    (bl / "1_wi-z.LY-DO.txt").write_text("thiếu thông tin meta: out", encoding="utf-8")
    nc = dl / "nghien-cuu" / "rome"
    nc.mkdir(parents=True)
    (nc / "a.txt").write_text("x" * 10, encoding="utf-8")
    (nc / "b.txt").write_text("y" * 5, encoding="utf-8")
    kenh = goc / "00_TRI_NAO" / "Kenh"
    kenh.mkdir(parents=True)
    (kenh / "Kenh-worth-it.md").write_text(
        "---\ntags: [kenh]\ntien-to: wi\n---\n# Kênh worth-it\n\n- **Phong cách:** Worth It?: review with a score\n",
        encoding="utf-8")


class TestThuThapMoRong(unittest.TestCase):
    # @spec AC-101
    def test_doc_du_nguon_va_thieu_de_tai(self):
        with tempfile.TemporaryDirectory() as tam:
            goc = Path(tam)
            tao_mo_rong(goc)
            kq = thu_thap_mo_rong(goc)
            self.assertEqual(len(kq.de_tai), 3)
            self.assertEqual(len(kq.storyboard), 2)
            self.assertEqual(len(kq.bi_loai), 1)
            self.assertEqual(kq.nghien_cuu["rome"], {"so_tep": 2, "so_byte": 15})
            self.assertEqual(kq.kenh["worth-it"]["tien_to"], "wi")
            (goc / "06_DU_LIEU" / "de-tai.json").unlink()
            kq2 = thu_thap_mo_rong(goc)
            self.assertEqual(kq2.de_tai, [])
            self.assertTrue(any("de-tai.json" in l for l in kq2.loi))


class TestLuatDeTai(unittest.TestCase):
    # @spec AC-102
    def test_luat_so_clip(self):
        bh = luat_de_tai([
            de_tai("a", "k", "da-viet", 40), de_tai("b", "k", "da-co-tap", 50), de_tai("c", "k", "thieu-canh", 10),
            de_tai("d", "k", "cho"),
        ])
        luat = bh["de-tai:clips"]
        self.assertEqual(luat["huong"], ">=")
        self.assertTrue(10 < luat["nguong"] < 50)
        self.assertIn("c", luat["bang_chung"])
        self.assertTrue(luat["cho_de_tai"])
        self.assertFalse(luat["cho_writer"])


class TestLuatStoryboard(unittest.TestCase):
    # @spec AC-103
    def test_luat_nguoi_va_loi_hay_gap(self):
        bh, loi = luat_storyboard([
            {"slug": "wi-x", "status": "PASS", "fails": [], "minutes": 8.5, "video_share": 0.95, "people_share": 0.65},
            {"slug": "wi-y", "status": "FAIL", "fails": ["people share low"], "minutes": 8.5, "video_share": 0.95,
             "people_share": 0.2},
        ])
        self.assertEqual(bh["storyboard:people_share"]["huong"], ">=")
        self.assertNotIn("storyboard:minutes", bh)  # không khác biệt thì không sinh luật
        self.assertIn("people share low", [l for l, _ in loi])


class TestLuatDinhDang(unittest.TestCase):
    # @spec AC-104
    def test_phan_nhom_ly_do_loai(self):
        self.assertEqual(nhom_bi_loai("thiếu thông tin meta: out"), "thieu-meta")
        self.assertEqual(nhom_bi_loai("thiếu bản tiếng Việt (meta.vi_script)"), "thieu-ban-viet")
        self.assertEqual(nhom_bi_loai("ngắn quá: 1110 từ (cần ≥ 1150 từ để đủ 8 phút)"), "qua-ngan")
        bh, dem = luat_dinh_dang([{"ma": "a", "ly_do": "thiếu thông tin meta: out"},
                                   {"ma": "b", "ly_do": "thiếu bản tiếng Việt (meta.vi_script)"}])
        self.assertIn("dinh-dang:thieu-meta", bh)
        self.assertIn("out", bh["dinh-dang:thieu-meta"]["loi_khuyen"])
        self.assertEqual(dem, {"thieu-ban-viet": 1, "thieu-meta": 1})


class TestHoSoKenh(unittest.TestCase):
    # @spec AC-105
    def test_ho_so_va_phien_ban(self):
        kq = KetQuaMoRong(
            de_tai=[de_tai("wi-a", "worth-it", "da-viet", 40, place="Rome"), de_tai("wi-b", "worth-it", "fail-storyboard", 10)],
            storyboard=[{"slug": "wi-x-en", "status": "PASS", "fails": [], "minutes": 8.4, "video_share": 1.0, "people_share": 0.7}],
            kenh={"worth-it": {"tien_to": "wi", "phong_cach": "Worth It?: review"}},
        )
        hs = ho_so_kenh(kq)["worth-it"]
        self.assertEqual(hs["phong_cach"], "Worth It?: review")
        self.assertEqual(hs["de_tai"], {"da-viet": 1, "fail-storyboard": 1})
        self.assertEqual(hs["ti_le_pass"], 1.0)
        self.assertEqual(hs["noi_da_lam"], ["Rome"])
        bh, tk, ho_so = sinh_tu_duy(kq)
        kho1, td1 = hop_nhat({"phien_ban": 0, "bai_hoc": {}, "thong_ke": {}, "lich_su": []}, bh, {"tu_duy": tk},
                             luc="t1", ho_so_kenh=ho_so)
        self.assertIn("cập nhật hồ sơ worth-it", td1)
        kho2, td2 = hop_nhat(kho1, bh, {"tu_duy": tk}, luc="t2", ho_so_kenh=ho_so)
        self.assertEqual(td2, [])
        self.assertEqual(kho2["phien_ban"], kho1["phien_ban"])


class TestXuatTuDuy(unittest.TestCase):
    # @spec AC-106
    def test_ba_muc_va_ngan_sach(self):
        with tempfile.TemporaryDirectory() as tam:
            goc = Path(tam)
            tao_mo_rong(goc)
            kq = thu_thap_mo_rong(goc)
            bh, tk, ho_so = sinh_tu_duy(kq)
            bh.update(luat_de_tai([de_tai("a", "k", "da-viet", 40), de_tai("b", "k", "da-viet", 50),
                                   de_tai("c", "k", "thieu-canh", 10)]))
            kho, _ = hop_nhat({"phien_ban": 0, "bai_hoc": {}, "thong_ke": {}, "lich_su": []}, bh, {"tu_duy": tk},
                              luc="t", ho_so_kenh=ho_so)
            cau_hinh = dict(MAC_DINH, ngan_sach_ky_tu=300)
            chung = "Bài học:\n" + "\n".join(f"- dòng gợi ý chung số {i} khá dài để vượt ngân sách" for i in range(20))
            tep = xuat_tu_duy(kho, goc / "ra", cau_hinh, chung)
            van_ban = tep["tu_duy"].read_text(encoding="utf-8")
            for muc in ("## 1. Nguyên tắc", "## 2. Hồ sơ từng kênh", "## 3. Cách chọn đề tài"):
                self.assertIn(muc, van_ban)
            self.assertIn("de-tai:clips", tep["goi_y_de_tai"].read_text(encoding="utf-8"))
            ds_kenh = [t for k, t in tep.items() if k.startswith("kenh:")]
            self.assertTrue(ds_kenh)
            for t in ds_kenh:
                self.assertLessEqual(len(t.read_text(encoding="utf-8").rstrip("\n")), 300)
            self.assertIn("Phong cách kênh", tao_goi_y_kenh(kho, "worth-it", chung, 300))


class TestNoi(unittest.TestCase):
    # @spec AC-107
    def test_chi_ghi_vao_tu_duy(self):
        with tempfile.TemporaryDirectory() as tam:
            goc = Path(tam) / "kenh"
            tao_du_lieu(goc)
            tao_mo_rong(goc)
            dau_ra = Path(tam) / "ra"
            chay_hoc(dict(MAC_DINH, du_lieu=str(goc), dau_ra=str(dau_ra)))

            def chup():
                return {p.relative_to(goc).as_posix(): p.stat().st_mtime_ns for p in goc.rglob("*") if p.is_file()}

            truoc = chup()
            da_chep = noi(goc, dau_ra)
            sau = chup()
            moi = set(sau) - set(truoc)
            self.assertTrue(moi)
            self.assertTrue(all(p.startswith("00_TRI_NAO/Tu-duy/") for p in moi))
            self.assertEqual({k: sau[k] for k in truoc}, truoc)
            ten = {t.name for t in da_chep}
            self.assertTrue({"TU-DUY.md", "goi-y-writer.txt", "goi-y-de-tai.txt", "goi-y-writer-worth-it.txt"} <= ten)
            with self.assertRaises(ValueError):
                kiem_dich(goc, goc / "06_DU_LIEU")
            self.assertEqual(dich_noi(goc), goc / "00_TRI_NAO" / "Tu-duy")


if __name__ == "__main__":
    unittest.main()
