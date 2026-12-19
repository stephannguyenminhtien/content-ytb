"""Xuất sổ tay cho writer và đoạn gợi ý chèn prompt theo ngân sách ký tự."""
# @spec FR-005
from __future__ import annotations

from pathlib import Path

from .ollama import viet_lai

TEP_SO_TAY = "SO-TAY-WRITER.md"
TEP_GOI_Y = "goi-y-writer.txt"


def bai_hoc_dat_nguong(kho: dict, nguong_tin_cay: float) -> list[tuple[str, dict]]:
    ds = [(k, b) for k, b in kho.get("bai_hoc", {}).items() if float(b.get("do_tin_cay", 0)) >= nguong_tin_cay]
    return sorted(ds, key=lambda kb: (-float(kb[1]["do_tin_cay"]), -len(kb[1].get("bang_chung", [])), kb[0]))


def cat_theo_ngan_sach(dong: list[str], ngan_sach: int) -> str:
    """Ghép từng dòng cho tới khi vượt ngân sách; không bao giờ cắt giữa dòng."""
    ket_qua: list[str] = []
    do_dai = 0
    for d in dong:
        them = len(d) + (1 if ket_qua else 0)
        if do_dai + them > ngan_sach:
            break
        ket_qua.append(d)
        do_dai += them
    return "\n".join(ket_qua)


def tao_goi_y(kho: dict, nguong_tin_cay: float, ngan_sach: int) -> str:
    dong = [f"Bài học từ sản xuất (kho v{kho.get('phien_ban', 0)}), làm đúng khi viết kịch bản:"]
    dong += [f"- {b['loi_khuyen']}" for _, b in bai_hoc_dat_nguong(kho, nguong_tin_cay) if b.get("cho_writer", True)]
    if len(dong) == 1:
        dong.append("- Chưa đủ dữ liệu để rút bài học tin cậy.")
    return cat_theo_ngan_sach(dong, ngan_sach)


def tao_so_tay(kho: dict, nguong_tin_cay: float) -> str:
    tk = kho.get("thong_ke", {})
    dong = [
        "# Sổ tay writer: bài học tự rút từ sản xuất",
        "",
        f"Kho tri thức phiên bản **{kho.get('phien_ban', 0)}**, cập nhật {kho.get('cap_nhat') or '-'}.",
        f"Dữ liệu: đạt {tk.get('dat', 0)} · cần xem {tk.get('can-xem', 0)} · trượt {tk.get('truot', 0)} · trùng đề tài {tk.get('trung', 0)}.",
        "",
        f"## Bài học đạt ngưỡng tin cậy (≥ {nguong_tin_cay:g})",
        "",
    ]
    dat = bai_hoc_dat_nguong(kho, nguong_tin_cay)
    if not dat:
        dong.append("Chưa đủ dữ liệu để rút bài học tin cậy.")
    for khoa, b in dat:
        dong.append(f"- **{khoa}** (tin cậy {float(b['do_tin_cay']):.2f}, {len(b.get('bang_chung', []))} bằng chứng): {b['loi_khuyen']}")
    con_lai = [(k, b) for k, b in kho.get("bai_hoc", {}).items() if (k, b) not in dat]
    if con_lai:
        dong += ["", "## Đang theo dõi (chưa đủ tin cậy)", ""]
        dong += [f"- {k} (tin cậy {float(b['do_tin_cay']):.2f}): {b['loi_khuyen']}" for k, b in sorted(con_lai)]
    mau = tk.get("mau_tieu_de_dat") or []
    if mau:
        dong += ["", "## Tiêu đề của các tập đã đạt", ""] + [f"- {t}" for t in mau]
    lich_su = kho.get("lich_su", [])[-5:]
    if lich_su:
        dong += ["", "## Lần học gần nhất", ""]
        for ls in reversed(lich_su):
            dong.append(f"- v{ls['phien_ban']} ({ls['luc']}): " + "; ".join(ls["thay_doi"][:6]))
    return "\n".join(dong) + "\n"


def xuat(kho: dict, dau_ra: Path, cau_hinh: dict, nhat_ky: list[str]) -> dict[str, Path]:
    dau_ra.mkdir(parents=True, exist_ok=True)
    nguong = float(cau_hinh["nguong_tin_cay"])
    ngan_sach = int(cau_hinh["ngan_sach_ky_tu"])
    goi_y = tao_goi_y(kho, nguong, ngan_sach)
    goi_y_moi = viet_lai(goi_y, cau_hinh.get("ollama", {}), nhat_ky)
    if goi_y_moi != goi_y:
        goi_y = cat_theo_ngan_sach(goi_y_moi.splitlines(), ngan_sach)
    tep_so_tay = dau_ra / TEP_SO_TAY
    tep_goi_y = dau_ra / TEP_GOI_Y
    tep_so_tay.write_text(tao_so_tay(kho, nguong), encoding="utf-8")
    tep_goi_y.write_text(goi_y + "\n", encoding="utf-8")
    return {"so_tay": tep_so_tay, "goi_y": tep_goi_y}
