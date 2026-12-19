"""Tư duy nội dung: luật từ lần tìm đề tài, storyboard, kịch bản bị loại; hồ sơ từng kênh."""
# @spec FR-102, FR-103, FR-104, FR-105
from __future__ import annotations

import re
from collections import Counter
from statistics import mean, median

from .dac_trung import chuan_hoa
from .hoc import _lam_tron, _phan_vi
from .nguon_mo_rong import KetQuaMoRong

DE_TAI_TOT = {"da-viet", "da-co-tap"}
DE_TAI_XAU = {"fail-storyboard", "thieu-canh"}

MO_TA_DE_TAI = {
    "clips": "số clip tìm được cho nơi đó",
    "people": "số clip có người thật",
}
MO_TA_STORYBOARD = {
    "minutes": "số phút lời dự kiến",
    "video_share": "tỉ lệ câu có video quay thật",
    "people_share": "tỉ lệ cảnh có người thật",
}
LOI_KHUYEN_DINH_DANG = {
    "thieu-ban-viet": "Luôn kèm bản tiếng Việt trong meta.vi_script.",
    "thieu-meta": "Điền đủ trường meta",
    "qua-ngan": "Lời đọc tiếng Anh ≥ 1.150 từ để video đủ 8 phút.",
    "json-loi": "Trả về JSON hợp lệ đúng khuôn (có segments, meta).",
    "trung": "Kiểm đề tài đã có trước khi viết, không nộp lại nơi đã làm.",
    "khac": "Đọc lý do loại gần nhất trong kich-ban-nap/bi-loai trước khi viết.",
}


def luat_nguong(khoa: str, nguon: str, tot: list[tuple[str, float]], xau: list[tuple[str, float]],
                mo_ta: str, cho_writer: bool, mau_loi_khuyen: str, huong_mong_doi: str | None = None) -> dict | None:
    """Luật ngưỡng dùng chung: hướng theo trung vị, ngưỡng theo phân vị nhóm tốt, tin cậy = độ chính xác cân bằng × cỡ mẫu.

    `huong_mong_doi`: nếu dữ liệu cho hướng ngược lẽ thường (vd. ít người hơn lại PASS, do nhiễu từ lỗi khác)
    thì không sinh luật, tránh dạy writer điều sai.
    """
    if not tot or not xau:
        return None
    vt = [v for _, v in tot]
    vx = [v for _, v in xau]
    mt, mx = median(vt), median(vx)
    lon = max(abs(mt), abs(mx))
    if lon == 0 or abs(mt - mx) / lon < 0.1:
        return None
    huong = ">=" if mt > mx else "<="
    if huong_mong_doi and huong != huong_mong_doi:
        return None
    nguong = _lam_tron(_phan_vi(vt, 0.25 if huong == ">=" else 0.75))

    def dat(v: float) -> bool:
        return v >= nguong if huong == ">=" else v <= nguong

    dung_tot = [m for m, v in tot if dat(v)]
    dung_xau = [m for m, v in xau if not dat(v)]
    chinh_xac = (len(dung_tot) / len(tot) + len(dung_xau) / len(xau)) / 2
    he_so = min(1.0, min(len(tot), len(xau)) / 3)
    ky_hieu = "≥" if huong == ">=" else "≤"
    return {
        "loai": "nguong",
        "nguon": nguon,
        "huong": huong,
        "nguong": nguong,
        "do_tin_cay": _lam_tron(chinh_xac * he_so),
        "bang_chung": sorted(dung_tot + dung_xau),
        "cho_writer": cho_writer,
        "cho_de_tai": nguon == "de-tai",
        "loi_khuyen": mau_loi_khuyen.format(mo_ta=mo_ta, ky_hieu=ky_hieu, nguong=f"{nguong:.4g}",
                                             tot=f"{mt:.3g}", xau=f"{mx:.3g}"),
    }


def luat_de_tai(de_tai: list[dict]) -> dict:
    bai_hoc: dict = {}
    co_canh = [d for d in de_tai if isinstance(d.get("canh"), dict)]
    for k, mo_ta in MO_TA_DE_TAI.items():
        tot = [(str(d.get("id")), float(d["canh"].get(k) or 0)) for d in co_canh if d.get("trang_thai") in DE_TAI_TOT]
        xau = [(str(d.get("id")), float(d["canh"].get(k) or 0)) for d in co_canh if d.get("trang_thai") in DE_TAI_XAU]
        luat = luat_nguong(f"de-tai:{k}", "de-tai", tot, xau, mo_ta, False,
                           "Chỉ nhận đề tài khi {mo_ta} {ky_hieu} {nguong} (đề tài viết được: trung vị {tot}; trượt cảnh: {xau}).",
                           huong_mong_doi=">=")
        if luat:
            bai_hoc[f"de-tai:{k}"] = luat
    return bai_hoc


def rut_gon_loi(loi: str) -> str:
    """Gom lỗi storyboard cùng loại: bỏ danh sách câu và thay số bằng N."""
    s = re.sub(r"\[[^\]]*\]", "", loi)
    s = re.sub(r"\d+(?:[.,]\d+)?", "N", s)
    return re.sub(r"\s+", " ", s).strip(" :.")


def luat_storyboard(storyboard: list[dict]) -> tuple[dict, list[list]]:
    bai_hoc: dict = {}
    for k, mo_ta in MO_TA_STORYBOARD.items():
        tot = [(s["slug"], float(s[k])) for s in storyboard if s["status"] == "PASS" and isinstance(s.get(k), (int, float))]
        xau = [(s["slug"], float(s[k])) for s in storyboard if s["status"] != "PASS" and isinstance(s.get(k), (int, float))]
        luat = luat_nguong(f"storyboard:{k}", "storyboard", tot, xau, mo_ta, True,
                           "Viết sao cho storyboard có {mo_ta} {ky_hieu} {nguong} (PASS: trung vị {tot}; FAIL: {xau}).",
                           huong_mong_doi=">=")
        if luat:
            bai_hoc[f"storyboard:{k}"] = luat
    dem = Counter(rut_gon_loi(f) for s in storyboard for f in s.get("fails", []))
    loi_hay_gap = [[loi, n] for loi, n in sorted(dem.items(), key=lambda x: (-x[1], x[0]))[:8]]
    return bai_hoc, loi_hay_gap


def nhom_bi_loai(ly_do: str) -> str:
    n = chuan_hoa(ly_do)
    if "vi_script" in n or "tieng viet" in n:
        return "thieu-ban-viet"
    if "meta" in n:
        return "thieu-meta"
    if "ngan qua" in n or "qua ngan" in n:
        return "qua-ngan"
    if "json" in n:
        return "json-loi"
    if "trung" in n:
        return "trung"
    return "khac"


def luat_dinh_dang(bi_loai: list[dict]) -> tuple[dict, dict]:
    nhom: dict[str, list[str]] = {}
    truong_thieu: Counter = Counter()
    for b in bi_loai:
        g = nhom_bi_loai(b["ly_do"])
        nhom.setdefault(g, []).append(b["ma"])
        if g == "thieu-meta" and ":" in b["ly_do"]:
            for t in b["ly_do"].split(":", 1)[1].split(","):
                if t.strip():
                    truong_thieu[t.strip()] += 1
    bai_hoc: dict = {}
    for g, ma in sorted(nhom.items()):
        loi_khuyen = LOI_KHUYEN_DINH_DANG[g]
        if g == "thieu-meta":
            loi_khuyen += (": " + ", ".join(t for t, _ in truong_thieu.most_common()) + ".") if truong_thieu else "."
        bai_hoc[f"dinh-dang:{g}"] = {
            "loai": "dinh-dang",
            "nguon": "bi-loai",
            "nhom": g,
            "do_tin_cay": _lam_tron(min(1.0, 0.5 + 0.1 * len(ma))),
            "bang_chung": sorted(ma),
            "cho_writer": True,
            "cho_de_tai": False,
            "loi_khuyen": loi_khuyen,
        }
    return bai_hoc, {g: len(ma) for g, ma in sorted(nhom.items())}


def ho_so_kenh(kq: KetQuaMoRong) -> dict:
    """Hồ sơ từng kênh: phong cách, tiền tố, đề tài theo trạng thái, storyboard, góc viết được, nơi đã làm."""
    tien_to = {v["tien_to"]: k for k, v in kq.kenh.items() if v.get("tien_to")}
    ten_kenh = set(kq.kenh) | {str(d.get("channel")) for d in kq.de_tai if d.get("channel")}
    sb_theo_kenh: dict[str, list[dict]] = {}
    for s in kq.storyboard:
        sb_theo_kenh.setdefault(tien_to.get(s["slug"].split("-", 1)[0], "khac"), []).append(s)
    if "khac" in sb_theo_kenh:
        ten_kenh.add("khac")
    ho_so: dict = {}
    for kenh in sorted(ten_kenh):
        dt = [d for d in kq.de_tai if d.get("channel") == kenh]
        sb = sb_theo_kenh.get(kenh, [])
        so_pass = sum(1 for s in sb if s["status"] == "PASS")
        phut = [float(s["minutes"]) for s in sb if isinstance(s.get("minutes"), (int, float))]
        xong = [d for d in dt if d.get("trang_thai") in DE_TAI_TOT]
        ho_so[kenh] = {
            "tien_to": kq.kenh.get(kenh, {}).get("tien_to", ""),
            "phong_cach": kq.kenh.get(kenh, {}).get("phong_cach", ""),
            "de_tai": dict(sorted(Counter(str(d.get("trang_thai")) for d in dt).items())),
            "storyboard_tong": len(sb),
            "storyboard_pass": so_pass,
            "ti_le_pass": _lam_tron(so_pass / len(sb)) if sb else None,
            "phut_tb": round(mean(phut), 1) if phut else None,
            "goc_viet_duoc": sorted({str(d.get("angle")) for d in xong if d.get("angle")})[:5],
            "noi_da_lam": sorted({str(d.get("place")) for d in xong if d.get("place")}),
        }
    return ho_so


def sinh_tu_duy(kq: KetQuaMoRong) -> tuple[dict, dict, dict]:
    """Trả (bai_hoc, thong_ke_tu_duy, ho_so_kenh)."""
    bai_hoc = luat_de_tai(kq.de_tai)
    luat_sb, loi_hay_gap = luat_storyboard(kq.storyboard)
    bai_hoc.update(luat_sb)
    luat_dd, nhom_loai = luat_dinh_dang(kq.bi_loai)
    bai_hoc.update(luat_dd)
    thong_ke = {
        "de_tai": dict(sorted(Counter(str(d.get("trang_thai")) for d in kq.de_tai).items())),
        "storyboard": {"PASS": sum(1 for s in kq.storyboard if s["status"] == "PASS"),
                       "FAIL": sum(1 for s in kq.storyboard if s["status"] != "PASS")},
        "loi_storyboard_hay_gap": loi_hay_gap,
        "bi_loai": nhom_loai,
        "nghien_cuu": {"so_noi": len(kq.nghien_cuu), "so_tep": sum(v["so_tep"] for v in kq.nghien_cuu.values())},
    }
    return bai_hoc, thong_ke, ho_so_kenh(kq)
