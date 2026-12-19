"""CLI `python -m tritue`: hoc, cham, trang-thai, do-thi, noi."""
# @spec FR-007, FR-107
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .cau_hinh import GOC_REPO, doc_cau_hinh, kiem_dau_ra
from .cham import cham
from .dac_trung import rut_dac_trung
from .do_thi import dung_do_thi
from .hoc import MauHoc, doc_kho, ghi_kho, hop_nhat, sinh_bai_hoc
from .nguon_mo_rong import thu_thap_mo_rong
from .nhan import gan_nhan
from .noi import noi
from .thu_thap import thu_thap
from .tu_duy import sinh_tu_duy
from .xuat import xuat
from .xuat_tu_duy import xuat_tu_duy

TEP_KHO = "kho-tri-thuc.json"
TEP_NHAT_KY = "nhat-ky.txt"


def chay_hoc(cau_hinh: dict) -> dict:
    """Một vòng tự học: thu thập (chỉ đọc) → đặc trưng → nhãn → học → xuất."""
    # @spec NFR-003 — đo thời gian mỗi vòng (ghi vào nhật ký) để theo dõi ngưỡng 120 giây.
    bat_dau = time.monotonic()
    du_lieu = Path(cau_hinh["du_lieu"])
    dau_ra = Path(cau_hinh["dau_ra"])
    kiem_dau_ra(du_lieu, dau_ra)
    nhat_ky: list[str] = []

    kq = thu_thap(du_lieu)
    nhat_ky.extend(kq.loi)
    mau: list[MauHoc] = []
    for bg in kq.ban_ghi:
        ket_qua, nhom = gan_nhan(bg)
        mau.append(MauHoc(
            ma=bg.ma, ket_qua=ket_qua, nhom_ly_do=nhom,
            dac_trung=rut_dac_trung(bg.kich_ban) if bg.kich_ban else None,
            tieu_de=str((bg.kich_ban or {}).get("title") or ""),
            ro_ly_do=bool(bg.ly_do or bg.ket_luan_bao_cao or bg.nguon == "da-dung"),
        ))

    bai_hoc, thong_ke = sinh_bai_hoc(mau)
    # @spec NFR-102 — nhánh tư duy (spec 002) chạy chung vòng, gộp vào cùng kho.
    kq_mr = thu_thap_mo_rong(du_lieu)
    nhat_ky.extend(kq_mr.loi)
    bai_hoc_td, thong_ke_td, ho_so = sinh_tu_duy(kq_mr)
    bai_hoc.update(bai_hoc_td)
    thong_ke["tu_duy"] = thong_ke_td
    tep_kho = dau_ra / TEP_KHO
    kho, thay_doi = hop_nhat(doc_kho(tep_kho), bai_hoc, thong_ke, ho_so_kenh=ho_so)
    if thay_doi:
        ghi_kho(tep_kho, kho)
    tep = xuat(kho, dau_ra, cau_hinh, nhat_ky)
    tep.update(xuat_tu_duy(kho, dau_ra, cau_hinh, tep["goi_y"].read_text(encoding="utf-8")))

    giay = round(time.monotonic() - bat_dau, 1)
    tom_tat = {
        "phien_ban": kho["phien_ban"],
        "so_ban_ghi": len(mau),
        "so_bai_hoc": len(kho["bai_hoc"]),
        "thay_doi": thay_doi,
        "giay": giay,
        "so_tay": str(tep["so_tay"]),
        "goi_y": str(tep["goi_y"]),
        "tu_duy": str(tep["tu_duy"]),
        "so_kenh": len(kho.get("ho_so_kenh", {})),
        "nhat_ky": nhat_ky,
    }
    dau_ra.mkdir(parents=True, exist_ok=True)
    with (dau_ra / TEP_NHAT_KY).open("a", encoding="utf-8") as f:
        luc = datetime.now(timezone.utc).isoformat(timespec="seconds")
        f.write(f"[{luc}] hoc: {len(mau)} bản ghi, kho v{kho['phien_ban']}, {len(thay_doi)} thay đổi, {giay}s\n")
        for d in nhat_ky:
            f.write(f"    {d}\n")
    return tom_tat


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tritue", description="Trí tuệ nội dung tự học cho video địa danh (chạy local, không tốn token).")
    p.add_argument("--du-lieu", help="Thư mục dữ liệu kênh (chỉ đọc). Mặc định Z:/KENH_YTB_DIA_DANH (Windows) hoặc /Volumes/NAS_DATA/KENH_YTB_DIA_DANH (Mac)")
    p.add_argument("--dau-ra", help="Thư mục đầu ra. Mặc định <repo>/tri-tue-out")
    p.add_argument("--cau-hinh", help="Tệp cấu hình JSON. Mặc định <repo>/tri-tue.json nếu có")
    sub = p.add_subparsers(dest="lenh", required=True)
    sub.add_parser("hoc", help="Chạy trọn vòng: thu thập → học → xuất sổ tay")
    c = sub.add_parser("cham", help="Chấm một kịch bản JSON mới theo kho tri thức")
    c.add_argument("tep")
    c.add_argument("--json", action="store_true", help="In kết quả dạng JSON")
    sub.add_parser("trang-thai", help="Xem phiên bản kho và bài học hiện có")
    d = sub.add_parser("do-thi", help="Dựng/cập nhật đồ thị Graphify cho repo (AST, không tốn token)")
    d.add_argument("--thu", action="store_true", help="Chỉ in câu lệnh, không chạy")
    n = sub.add_parser("noi", help="Chép tư duy và gợi ý vào <dữ liệu>/00_TRI_NAO/Tu-duy để writer trên Mac mini đọc")
    n.add_argument("--thu", action="store_true", help="Chỉ in danh sách tệp sẽ chép")
    return p


def main(argv: list[str] | None = None) -> int:
    for luong in (sys.stdout, sys.stderr):
        try:
            luong.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    a = _parser().parse_args(argv)
    cau_hinh = doc_cau_hinh(Path(a.cau_hinh) if a.cau_hinh else None, {"du_lieu": a.du_lieu, "dau_ra": a.dau_ra})
    dau_ra = Path(cau_hinh["dau_ra"])

    if a.lenh == "hoc":
        try:
            tt = chay_hoc(cau_hinh)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Lỗi: {exc}", file=sys.stderr)
            return 2
        print(f"Đã học {tt['so_ban_ghi']} kịch bản trong {tt['giay']}s. Kho tri thức v{tt['phien_ban']}, {tt['so_bai_hoc']} bài học.")
        print("Thay đổi: " + ("; ".join(tt["thay_doi"]) if tt["thay_doi"] else "không có (dữ liệu không đổi)"))
        for d in tt["nhat_ky"]:
            print(f"  ! {d}")
        print(f"Sổ tay: {tt['so_tay']}\nGợi ý writer: {tt['goi_y']}\nTư duy: {tt['tu_duy']} ({tt['so_kenh']} hồ sơ kênh)")
        return 0

    if a.lenh == "cham":
        tep = Path(a.tep)
        if not tep.is_file():
            print(f"Lỗi: không có tệp {tep}", file=sys.stderr)
            return 2
        kho = doc_kho(dau_ra / TEP_KHO)
        kq = cham(json.loads(tep.read_text(encoding="utf-8")), kho, float(cau_hinh["nguong_tin_cay"]))
        if a.json:
            print(json.dumps(kq, ensure_ascii=False, indent=2))
        else:
            print(f"Điểm {kq['diem']}/100 · rủi ro {kq['rui_ro']} · kho v{kho.get('phien_ban', 0)}")
            if kq["ghi_chu"]:
                print(kq["ghi_chu"])
            for v in kq["viec_can_sua"]:
                print(f"  - {v}")
        return 0

    if a.lenh == "trang-thai":
        kho = doc_kho(dau_ra / TEP_KHO)
        print(f"Kho tri thức v{kho.get('phien_ban', 0)} (cập nhật {kho.get('cap_nhat') or '-'}), {len(kho.get('bai_hoc', {}))} bài học")
        for k, b in sorted(kho.get("bai_hoc", {}).items(), key=lambda kb: -float(kb[1]["do_tin_cay"])):
            print(f"  {float(b['do_tin_cay']):.2f}  {k}  ({len(b.get('bang_chung', []))} bằng chứng)")
        return 0

    if a.lenh == "noi":
        try:
            da_chep = noi(Path(cau_hinh["du_lieu"]), dau_ra, thu=a.thu)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Lỗi: {exc}", file=sys.stderr)
            return 2
        print(("Sẽ chép " if a.thu else "Đã chép ") + f"{len(da_chep)} tệp vào {da_chep[0].parent}:")
        for t in da_chep:
            print(f"  {t.name}")
        return 0

    if a.lenh == "do-thi":
        ma, thong_diep = dung_do_thi(GOC_REPO, thu=a.thu)
        print(thong_diep)
        return ma
    return 1
