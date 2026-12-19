"""So sánh nhóm đạt / nhóm xấu, sinh bài học và hợp nhất vào kho tri thức có phiên bản."""
# @spec FR-004
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from .dac_trung import DAC_TRUNG_SO, TEN_DAC_TRUNG
from .nhan import NHOM_KHONG_DO_KICH_BAN

LOI_KHUYEN_LY_DO = {
    "hinh-lech": "Mỗi câu ghi truy vấn cảnh nêu tên nơi và chủ thể cụ thể của câu đó (không ghi chung chung), cụm ≥ 3 cảnh toàn-trung-cận để hình khớp lời.",
    "qua-ngan": "Viết đủ dài: tiếng Anh ≥ 1.150 từ lời đọc để video ≥ 8:15 với giọng thật.",
    "trung-de-tai": "Kiểm registry/đề tài đã dựng trước khi viết; không viết lại nơi đã có video ở kênh đó.",
    "nhac": "Chỉ chọn nhạc CC0, phạm vi công cộng, YouTube Audio Library hoặc tự tạo; ghi công đủ link.",
    "am-thanh": "Lỗi âm thanh lúc dựng (độ lớn/LUFS): việc của đội dựng, không phải sửa kịch bản.",
    "khac": "Đọc lý do tạm dừng gần nhất trong kich-ban-tam-dung trước khi viết đề tài tương tự.",
}


@dataclass
class MauHoc:
    ma: str
    ket_qua: str
    nhom_ly_do: str
    dac_trung: dict | None
    tieu_de: str = ""
    ro_ly_do: bool = True


def _phan_vi(gia_tri: list[float], p: float) -> float:
    s = sorted(gia_tri)
    if not s:
        return 0.0
    k = (len(s) - 1) * p
    duoi = int(k)
    tren = min(duoi + 1, len(s) - 1)
    return s[duoi] + (s[tren] - s[duoi]) * (k - duoi)


def _lam_tron(x: float) -> float:
    return round(float(x), 4)


def sinh_bai_hoc(mau: list[MauHoc]) -> tuple[dict, dict]:
    """Trả (bai_hoc, thong_ke) tính từ dữ liệu của lần chạy này."""
    thong_ke: dict = {"dat": 0, "can-xem": 0, "truot": 0, "trung": 0, "ly_do": {}}
    for m in mau:
        thong_ke[m.ket_qua] = thong_ke.get(m.ket_qua, 0) + 1
        if m.nhom_ly_do:
            thong_ke["ly_do"][m.nhom_ly_do] = thong_ke["ly_do"].get(m.nhom_ly_do, 0) + 1

    bai_hoc: dict = {}
    tot = [m for m in mau if m.ket_qua == "dat" and m.dac_trung]
    xau = [
        m for m in mau
        if m.ket_qua in ("truot", "can-xem") and m.dac_trung and m.ro_ly_do and m.nhom_ly_do not in NHOM_KHONG_DO_KICH_BAN
    ]
    if tot and xau:
        he_so_mau = min(1.0, min(len(tot), len(xau)) / 3)
        for k in DAC_TRUNG_SO:
            vt = [float(m.dac_trung[k]) for m in tot]
            vx = [float(m.dac_trung[k]) for m in xau]
            mt, mx = median(vt), median(vx)
            lon = max(abs(mt), abs(mx))
            if lon == 0 or abs(mt - mx) / lon < 0.1:
                continue
            huong = ">=" if mt > mx else "<="
            if set(vt) | set(vx) <= {0.0, 1.0}:  # đặc trưng có/không
                nguong = 1.0 if huong == ">=" else 0.0
            else:
                nguong = _lam_tron(_phan_vi(vt, 0.25 if huong == ">=" else 0.75))

            def dat_luat(v: float) -> bool:
                return v >= nguong if huong == ">=" else v <= nguong

            dung_tot = [m.ma for m in tot if dat_luat(float(m.dac_trung[k]))]
            dung_xau = [m.ma for m in xau if not dat_luat(float(m.dac_trung[k]))]
            # Độ chính xác cân bằng: không bị nhóm đông hơn kéo lệch; nhân hệ số cỡ mẫu.
            chinh_xac = (len(dung_tot) / len(tot) + len(dung_xau) / len(xau)) / 2
            ky_hieu = "≥" if huong == ">=" else "≤"
            bai_hoc[f"dac-trung:{k}"] = {
                "loai": "dac-trung",
                "dac_trung": k,
                "huong": huong,
                "nguong": nguong,
                "do_tin_cay": _lam_tron(chinh_xac * he_so_mau),
                "bang_chung": sorted(dung_tot + dung_xau),
                "cho_writer": True,
                "loi_khuyen": (
                    f"Giữ {TEN_DAC_TRUNG[k]} {ky_hieu} {nguong:.4g} "
                    f"(kịch bản đạt: trung vị {mt:.3g}; kịch bản trượt: trung vị {mx:.3g})."
                ),
            }

    for nhom in sorted({m.nhom_ly_do for m in mau if m.nhom_ly_do and m.ro_ly_do}):
        ma = sorted(m.ma for m in mau if m.nhom_ly_do == nhom and m.ro_ly_do)
        bai_hoc[f"ly-do:{nhom}"] = {
            "loai": "ly-do",
            "nhom": nhom,
            "do_tin_cay": _lam_tron(min(1.0, 0.5 + 0.1 * len(ma))),
            "bang_chung": ma,
            "cho_writer": nhom not in NHOM_KHONG_DO_KICH_BAN,
            "loi_khuyen": LOI_KHUYEN_LY_DO.get(nhom, LOI_KHUYEN_LY_DO["khac"]),
        }

    thong_ke["mau_tieu_de_dat"] = sorted({m.tieu_de for m in mau if m.ket_qua == "dat" and m.tieu_de})[-8:]
    return bai_hoc, thong_ke


def kho_rong() -> dict:
    return {"phien_ban": 0, "cap_nhat": "", "bai_hoc": {}, "thong_ke": {}, "lich_su": []}


def doc_kho(tep: Path) -> dict:
    if tep.is_file():
        return json.loads(tep.read_text(encoding="utf-8"))
    return kho_rong()


def hop_nhat(kho: dict, bai_hoc_moi: dict, thong_ke_moi: dict, luc: str | None = None,
             ho_so_kenh: dict | None = None) -> tuple[dict, list[str]]:
    """Cộng dồn bằng chứng (phép hợp tập), cập nhật ngưỡng; tăng phiên bản chỉ khi kho thật sự đổi."""
    # @spec FR-105 — hồ sơ kênh cũng nằm trong kho và đổi thì tăng phiên bản.
    kho = json.loads(json.dumps(kho))
    thay_doi: list[str] = []
    for khoa, moi in bai_hoc_moi.items():
        cu = kho["bai_hoc"].get(khoa)
        if cu is None:
            kho["bai_hoc"][khoa] = moi
            thay_doi.append(f"thêm {khoa} ({len(moi['bang_chung'])} bằng chứng)")
            continue
        gop = dict(moi)
        gop["bang_chung"] = sorted(set(cu.get("bang_chung", [])) | set(moi["bang_chung"]))
        them = len(gop["bang_chung"]) - len(cu.get("bang_chung", []))
        if them:
            thay_doi.append(f"{khoa}: +{them} bằng chứng")
        for truong in ("nguong", "huong", "do_tin_cay", "loi_khuyen"):
            if truong in moi and cu.get(truong) != moi[truong]:
                thay_doi.append(f"{khoa}: {truong} {cu.get(truong)} → {moi[truong]}")
        kho["bai_hoc"][khoa] = gop
    if ho_so_kenh is not None:
        ho_so_kenh = json.loads(json.dumps(ho_so_kenh))
        cu_hs = kho.get("ho_so_kenh", {})
        for kenh in sorted(set(cu_hs) | set(ho_so_kenh)):
            if cu_hs.get(kenh) != ho_so_kenh.get(kenh):
                thay_doi.append(f"cập nhật hồ sơ {kenh}")
        kho["ho_so_kenh"] = ho_so_kenh
    thong_ke_moi = json.loads(json.dumps(thong_ke_moi))
    if kho.get("thong_ke") != thong_ke_moi:
        kho["thong_ke"] = thong_ke_moi
        thay_doi.append("cập nhật thống kê")
    if thay_doi:
        kho["phien_ban"] = int(kho.get("phien_ban", 0)) + 1
        kho["cap_nhat"] = luc or datetime.now(timezone.utc).isoformat(timespec="seconds")
        kho.setdefault("lich_su", []).append({"phien_ban": kho["phien_ban"], "luc": kho["cap_nhat"], "thay_doi": thay_doi})
    return kho, thay_doi


def ghi_kho(tep: Path, kho: dict) -> None:
    tep.parent.mkdir(parents=True, exist_ok=True)
    tam = tep.with_suffix(".tmp")
    tam.write_text(json.dumps(kho, ensure_ascii=False, indent=2), encoding="utf-8")
    tam.replace(tep)
