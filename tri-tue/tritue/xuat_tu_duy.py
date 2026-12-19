"""Xuất bản tư duy: TU-DUY.md, gợi ý chọn đề tài và gợi ý writer theo từng kênh."""
# @spec FR-106
from __future__ import annotations

from pathlib import Path

from .xuat import bai_hoc_dat_nguong, cat_theo_ngan_sach

TEP_TU_DUY = "TU-DUY.md"
TEP_GOI_Y_DE_TAI = "goi-y-de-tai.txt"
MAU_GOI_Y_KENH = "goi-y-writer-{kenh}.txt"

TEN_NGUON = {"de-tai": "tìm đề tài", "storyboard": "storyboard", "bi-loai": "kịch bản bị loại"}


def _nguon(b: dict) -> str:
    return TEN_NGUON.get(b.get("nguon", ""), "kịch bản đã viết")


def _dong_ho_so(kenh: str, hs: dict) -> list[str]:
    dong = [f"### {kenh}" + (f" (`{hs['tien_to']}`)" if hs.get("tien_to") else "")]
    if hs.get("phong_cach"):
        dong.append(f"- Phong cách: {hs['phong_cach']}")
    if hs.get("de_tai"):
        dong.append("- Đề tài: " + ", ".join(f"{k} {v}" for k, v in hs["de_tai"].items()))
    if hs.get("storyboard_tong"):
        tl = hs.get("ti_le_pass")
        dong.append(f"- Storyboard: PASS {hs['storyboard_pass']}/{hs['storyboard_tong']}"
                    + (f" ({tl:.0%})" if tl is not None else "")
                    + (f", trung bình {hs['phut_tb']} phút" if hs.get("phut_tb") is not None else ""))
    if hs.get("goc_viet_duoc"):
        dong.append("- Góc đã viết được: " + "; ".join(hs["goc_viet_duoc"]))
    if hs.get("noi_da_lam"):
        dong.append("- Nơi đã làm (tránh trùng): " + ", ".join(hs["noi_da_lam"]))
    return dong


def tao_tu_duy(kho: dict, nguong_tin_cay: float) -> str:
    tk = kho.get("thong_ke", {})
    td = tk.get("tu_duy", {})
    dat = bai_hoc_dat_nguong(kho, nguong_tin_cay)
    dong = [
        "# Tư duy nội dung: tự học từ tìm đề tài, kịch bản và thông tin kênh",
        "",
        f"Kho tri thức phiên bản **{kho.get('phien_ban', 0)}**, cập nhật {kho.get('cap_nhat') or '-'}. "
        "Tệp này do `python -m tritue hoc` tự viết lại sau mỗi vòng học; đừng sửa tay.",
        "",
        f"## 1. Nguyên tắc (tin cậy ≥ {nguong_tin_cay:g}, từ mọi nguồn)",
        "",
    ]
    if not dat:
        dong.append("Chưa đủ dữ liệu để rút nguyên tắc tin cậy.")
    for khoa, b in dat:
        dong.append(f"- **{khoa}** [{_nguon(b)}] (tin cậy {float(b['do_tin_cay']):.2f}, "
                    f"{len(b.get('bang_chung', []))} bằng chứng): {b['loi_khuyen']}")

    dong += ["", "## 2. Hồ sơ từng kênh", ""]
    ho_so = kho.get("ho_so_kenh", {})
    if not ho_so:
        dong.append("Chưa có hồ sơ kênh.")
    for kenh, hs in ho_so.items():
        dong += _dong_ho_so(kenh, hs) + [""]

    dong += ["## 3. Cách chọn đề tài", ""]
    luat_dt = sorted(((k, b) for k, b in kho.get("bai_hoc", {}).items() if b.get("cho_de_tai")),
                     key=lambda kb: -float(kb[1]["do_tin_cay"]))
    for khoa, b in luat_dt:
        dong.append(f"- **{khoa}** (tin cậy {float(b['do_tin_cay']):.2f}): {b['loi_khuyen']}")
    if not luat_dt:
        dong.append("- Chưa đủ đề tài viết được và đề tài trượt cảnh để so.")
    dong.append("- Không chọn nơi đã có trong mục \"Nơi đã làm\" của kênh đó (xem hồ sơ kênh).")
    loi = td.get("loi_storyboard_hay_gap") or []
    if loi:
        dong += ["", "Lỗi storyboard hay gặp (nên tránh ngay từ lúc chọn đề tài và viết):", ""]
        dong += [f"- {n} lần: {l}" for l, n in loi]
    nc = td.get("nghien_cuu") or {}
    if nc:
        dong += ["", f"Tài liệu nghiên cứu hiện có: {nc.get('so_noi', 0)} nơi, {nc.get('so_tep', 0)} tệp."]

    con_lai = sorted(k for k, b in kho.get("bai_hoc", {}).items() if (k, b) not in dat)
    if con_lai:
        dong += ["", "## Đang theo dõi (chưa đủ tin cậy)", ""]
        dong += [f"- {k} (tin cậy {float(kho['bai_hoc'][k]['do_tin_cay']):.2f}): {kho['bai_hoc'][k]['loi_khuyen']}"
                 for k in con_lai]
    return "\n".join(dong) + "\n"


def tao_goi_y_de_tai(kho: dict, ngan_sach: int) -> str:
    dong = [f"Gợi ý chọn đề tài (kho v{kho.get('phien_ban', 0)}):"]
    for khoa, b in sorted(((k, b) for k, b in kho.get("bai_hoc", {}).items() if b.get("cho_de_tai")),
                          key=lambda kb: -float(kb[1]["do_tin_cay"])):
        dong.append(f"- [{khoa}, tin cậy {float(b['do_tin_cay']):.2f}] {b['loi_khuyen']}")
    for l, n in (kho.get("thong_ke", {}).get("tu_duy", {}).get("loi_storyboard_hay_gap") or [])[:3]:
        dong.append(f"- Lỗi storyboard hay gặp ({n} lần): {l}")
    for kenh, hs in kho.get("ho_so_kenh", {}).items():
        if hs.get("noi_da_lam"):
            dong.append(f"- {kenh} đã làm: " + ", ".join(hs["noi_da_lam"]))
    return cat_theo_ngan_sach(dong, ngan_sach)


def tao_goi_y_kenh(kho: dict, kenh: str, goi_y_chung: str, ngan_sach: int) -> str:
    hs = kho.get("ho_so_kenh", {}).get(kenh, {})
    dong = [f"Gợi ý viết cho kênh {kenh} (kho v{kho.get('phien_ban', 0)}):"]
    if hs.get("phong_cach"):
        dong.append(f"- Phong cách kênh: {hs['phong_cach']}")
    if hs.get("noi_da_lam"):
        dong.append("- Đã làm, không viết lại: " + ", ".join(hs["noi_da_lam"]))
    if hs.get("goc_viet_duoc"):
        dong.append("- Góc từng viết được: " + "; ".join(hs["goc_viet_duoc"][:3]))
    dong += [d for d in goi_y_chung.splitlines()[1:] if d.startswith("- ")]
    return cat_theo_ngan_sach(dong, ngan_sach)


def xuat_tu_duy(kho: dict, dau_ra: Path, cau_hinh: dict, goi_y_chung: str) -> dict[str, Path]:
    dau_ra.mkdir(parents=True, exist_ok=True)
    nguong = float(cau_hinh["nguong_tin_cay"])
    ngan_sach = int(cau_hinh["ngan_sach_ky_tu"])
    tep = {"tu_duy": dau_ra / TEP_TU_DUY, "goi_y_de_tai": dau_ra / TEP_GOI_Y_DE_TAI}
    tep["tu_duy"].write_text(tao_tu_duy(kho, nguong), encoding="utf-8")
    tep["goi_y_de_tai"].write_text(tao_goi_y_de_tai(kho, ngan_sach) + "\n", encoding="utf-8")
    for kenh in kho.get("ho_so_kenh", {}):
        if kenh == "khac":
            continue
        t = dau_ra / MAU_GOI_Y_KENH.format(kenh=kenh)
        t.write_text(tao_goi_y_kenh(kho, kenh, goi_y_chung, ngan_sach) + "\n", encoding="utf-8")
        tep[f"kenh:{kenh}"] = t
    return tep
