"""Kiểm thử spec 001-tri-tue-noi-dung (trí tuệ nội dung tự học)."""
import json
import tempfile
import unittest
from pathlib import Path

from tritue.cau_hinh import GOC_REPO, MAC_DINH, kiem_dau_ra
from tritue.cham import cham
from tritue.cli import chay_hoc
from tritue.dac_trung import rut_dac_trung
from tritue.do_thi import dung_do_thi
from tritue.hoc import MauHoc, hop_nhat, sinh_bai_hoc
from tritue.nhan import nhan_van_ban
from tritue.thu_thap import thu_thap
from tritue.xuat import tao_goi_y


def kich_ban(landmark="Venice", out="", cum=(3, 3, 3, 3), ten_trong_truy_van=(True, True, True, True), title="Venice 2030"):
    beats = []
    for i, (n_cum, co_ten) in enumerate(zip(cum, ten_trong_truy_van)):
        q = f"{landmark.lower()} canal {i}" if co_ten else f"gondola ride {i}"
        beats.append({
            "text": "one two three four five",
            "query": q,
            "cluster": [{"query": q} for _ in range(n_cum)],
        })
    return {
        "title": title,
        "why_watch": "Vì sao xem.",
        "segments": [{"heading": "Hook", "beats": beats}],
        "facts": [{"claim": "x", "source_url": "https://a"}, {"claim": "y"}],
        "meta": {"landmark": landmark, "channel": "c", "market": "en", "out": out},
    }


def tao_du_lieu(goc: Path) -> None:
    da = goc / "06_DU_LIEU" / "kich-ban-da-dung"
    tam = goc / "06_DU_LIEU" / "kich-ban-tam-dung"
    bc = goc / "05_DAU_RA"
    for d in (da, tam, bc):
        d.mkdir(parents=True)
    (da / "202601010000_a.json").write_text(
        json.dumps(kich_ban(out="KENH/k/2026-01-01_a")), encoding="utf-8")
    (da / "202601010100_b.json").write_text(
        json.dumps(kich_ban(landmark="Rome", out="KENH/k/2026-01-01_b", title="Rome")), encoding="utf-8")
    (tam / "202601010200_c.json").write_text(
        json.dumps(kich_ban(landmark="Alps", cum=(0, 0, 0, 0), ten_trong_truy_van=(False,) * 4, title="Alps")),
        encoding="utf-8")
    (tam / "202601010200_c.LY-DO.txt").write_text("hình khớp lời 5%, đúng địa danh 100%", encoding="utf-8")
    (tam / "202601010200_c.LY-DO.da-sua.txt").write_text("đã xử lý", encoding="utf-8")
    (bc / "BAO-CAO.md").write_text(
        "# Báo cáo\n\n| Lúc | Tập | Dài | Âm thanh | Hình | Kết luận | Thư mục |\n|---|---|---|---|---|---|---|\n"
        "| 2026-01-01 10:00 | A | 8:40 | đạt | - / - | **GỬI ĐƯỢC** | /x/output/KENH/k/2026-01-01_a |\n"
        "| 2026-01-01 11:00 | B | 8:20 | lỗi | - / - | **CẦN XEM** | KENH/k/2026-01-01_b (khôi phục) |\n",
        encoding="utf-8")


class TestThuThap(unittest.TestCase):
    # @spec AC-001
    def test_thu_thap_doc_kich_ban_ly_do_va_bao_cao(self):
        with tempfile.TemporaryDirectory() as t:
            goc = Path(t)
            tao_du_lieu(goc)
            truoc = sorted(p.relative_to(goc).as_posix() for p in goc.rglob("*"))
            kq = thu_thap(goc)
            self.assertEqual(len(kq.ban_ghi), 3)
            theo_ma = {b.ma: b for b in kq.ban_ghi}
            self.assertIn("hình khớp lời", theo_ma["202601010200_c"].ly_do)
            self.assertEqual(theo_ma["202601010000_a"].ket_luan_bao_cao, "GỬI ĐƯỢC (âm thanh đạt)")
            self.assertIn("CẦN XEM", theo_ma["202601010100_b"].ket_luan_bao_cao)
            self.assertEqual(len(kq.dong_bao_cao), 2)
            # NFR-001: thu thập không tạo, đổi hay xóa tệp nào trong dữ liệu.
            self.assertEqual(truoc, sorted(p.relative_to(goc).as_posix() for p in goc.rglob("*")))


class TestDacTrung(unittest.TestCase):
    # @spec AC-002
    def test_rut_dac_trung(self):
        kb = kich_ban(cum=(3, 3, 1, 0), ten_trong_truy_van=(True, True, True, False))
        dt = rut_dac_trung(kb)
        self.assertEqual(dt["so_cau"], 4)
        self.assertAlmostEqual(dt["ti_le_cum_3"], 0.5)
        self.assertAlmostEqual(dt["ti_le_truy_van_co_ten"], 0.75)
        self.assertEqual(dt["so_tu"], 20)
        self.assertEqual(dt["so_du_kien_co_nguon"], 1)
        self.assertEqual(dt["tieu_de_co_so"], 1)


class TestNhan(unittest.TestCase):
    # @spec AC-003
    def test_gan_nhan(self):
        self.assertEqual(nhan_van_ban("hình khớp lời 5%, đúng địa danh 100% (57 ô)"), ("truot", "hinh-lech"))
        self.assertEqual(nhan_van_ban("Trùng: đã có video ở KENH/x. Không đưa vào hàng dựng lại."), ("trung", "trung-de-tai"))
        self.assertEqual(nhan_van_ban("**GỬI ĐƯỢC**", la_bao_cao=True), ("dat", ""))
        self.assertEqual(nhan_van_ban("CẦN XEM (âm thanh lỗi)", la_bao_cao=True), ("can-xem", "am-thanh"))


class TestHoc(unittest.TestCase):
    # @spec AC-004
    def test_hop_nhat_cong_don_bang_chung(self):
        kho = {
            "phien_ban": 1, "cap_nhat": "t0", "thong_ke": {},
            "bai_hoc": {"dac-trung:ti_le_cum_3": {"loai": "dac-trung", "dac_trung": "ti_le_cum_3", "huong": ">=",
                                                 "nguong": 1.0, "do_tin_cay": 0.3, "bang_chung": ["a", "b", "c"],
                                                 "loi_khuyen": "x"}},
            "lich_su": [{"phien_ban": 1, "luc": "t0", "thay_doi": ["thêm"]}],
        }
        mau = [
            MauHoc("d", "dat", "", rut_dac_trung(kich_ban())),
            MauHoc("e", "truot", "hinh-lech", rut_dac_trung(kich_ban(cum=(0, 0, 0, 0)))),
        ]
        bai_hoc, thong_ke = sinh_bai_hoc(mau)
        moi, thay_doi = hop_nhat(kho, bai_hoc, thong_ke, luc="t1")
        bh = moi["bai_hoc"]["dac-trung:ti_le_cum_3"]
        self.assertEqual(bh["bang_chung"], ["a", "b", "c", "d", "e"])
        self.assertEqual(list(moi["bai_hoc"]).count("dac-trung:ti_le_cum_3"), 1)
        self.assertEqual(moi["phien_ban"], 2)
        self.assertEqual(len(moi["lich_su"]), 2)
        self.assertTrue(thay_doi)

    # @spec AC-007
    def test_hoc_hai_lan_khong_doi_phien_ban(self):
        with tempfile.TemporaryDirectory() as t:
            goc = Path(t) / "du-lieu"
            goc.mkdir()
            tao_du_lieu(goc)
            cau_hinh = {**MAC_DINH, "du_lieu": str(goc), "dau_ra": str(Path(t) / "ra")}
            lan1 = chay_hoc(cau_hinh)
            lan2 = chay_hoc(cau_hinh)
            self.assertGreaterEqual(lan1["phien_ban"], 1)
            self.assertEqual(lan2["phien_ban"], lan1["phien_ban"])
            self.assertEqual(lan2["thay_doi"], [])
            # NFR-001: không cho ghi đầu ra vào trong dữ liệu kênh.
            with self.assertRaises(ValueError):
                kiem_dau_ra(goc, goc / "ra")


class TestXuat(unittest.TestCase):
    # @spec AC-005
    def test_goi_y_chi_bai_dat_nguong_va_trong_ngan_sach(self):
        kho = {"phien_ban": 4, "bai_hoc": {
            "a": {"do_tin_cay": 0.9, "bang_chung": ["1"], "loi_khuyen": "BAI-HOC-CAO " + "x" * 40},
            "b": {"do_tin_cay": 0.2, "bang_chung": ["2"], "loi_khuyen": "BAI-HOC-THAP"},
            "c": {"do_tin_cay": 0.95, "bang_chung": ["3"], "loi_khuyen": "BAI-AM-THANH", "cho_writer": False},
            "d": {"do_tin_cay": 0.8, "bang_chung": ["4"], "loi_khuyen": "BAI-DAI " + "y" * 500},
        }}
        goi_y = tao_goi_y(kho, nguong_tin_cay=0.6, ngan_sach=200)
        self.assertIn("BAI-HOC-CAO", goi_y)
        self.assertNotIn("BAI-HOC-THAP", goi_y)
        self.assertNotIn("BAI-AM-THANH", goi_y)
        self.assertNotIn("BAI-DAI", goi_y)  # vượt ngân sách thì bỏ, không cắt giữa dòng
        self.assertLessEqual(len(goi_y), 200)


class TestCham(unittest.TestCase):
    # @spec AC-006
    def test_cham_kich_ban_thieu_cum_canh(self):
        kho = {"bai_hoc": {"dac-trung:ti_le_cum_3": {"loai": "dac-trung", "dac_trung": "ti_le_cum_3", "huong": ">=",
                                                     "nguong": 0.8, "do_tin_cay": 0.9, "bang_chung": [],
                                                     "loi_khuyen": "x"}}}
        kq = cham(kich_ban(cum=(3, 0, 0, 0, 0), ten_trong_truy_van=(True,) * 5), kho)
        self.assertAlmostEqual(kq["dac_trung"]["ti_le_cum_3"], 0.2)
        self.assertNotEqual(kq["rui_ro"], "thap")
        self.assertTrue(any("cụm" in v for v in kq["viec_can_sua"]))
        tot = cham(kich_ban(), kho)
        self.assertEqual((tot["diem"], tot["rui_ro"]), (100, "thap"))


class TestOllama(unittest.TestCase):
    # @spec AC-008
    def test_ollama_khong_ket_noi_van_hoan_thanh(self):
        with tempfile.TemporaryDirectory() as t:
            goc = Path(t) / "du-lieu"
            goc.mkdir()
            tao_du_lieu(goc)
            cau_hinh = {**MAC_DINH, "du_lieu": str(goc), "dau_ra": str(Path(t) / "ra"),
                        "ollama": {"bat": True, "url": "http://127.0.0.1:9", "model": "qwen3:8b", "gioi_han_giay": 2}}
            tt = chay_hoc(cau_hinh)
            self.assertTrue(any("Bỏ qua Ollama" in d for d in tt["nhat_ky"]))
            self.assertTrue(Path(tt["goi_y"]).read_text(encoding="utf-8").startswith("Bài học từ sản xuất"))


class TestDoThi(unittest.TestCase):
    # @spec AC-009
    def test_do_thi_che_do_thu_va_huong_dan_agent(self):
        ma, lenh = dung_do_thi(GOC_REPO, thu=True)
        self.assertEqual(ma, 0)
        self.assertIn(" update ", f" {lenh} ")
        self.assertIn(str(GOC_REPO.resolve()), lenh)
        agents = (GOC_REPO / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("graphify-out/", agents)
        self.assertIn("Tra đồ thị trước", agents)


if __name__ == "__main__":
    unittest.main()
