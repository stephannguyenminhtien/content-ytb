"""Chấm kịch bản mới theo kho tri thức."""
# @spec FR-006
from __future__ import annotations

from .dac_trung import TEN_DAC_TRUNG, rut_dac_trung


def cham(kich_ban: dict, kho: dict, nguong_tin_cay: float = 0.0) -> dict:
    """Điểm 0-100 = tỉ trọng (theo độ tin cậy) các luật đặc trưng mà kịch bản đạt."""
    dt = rut_dac_trung(kich_ban)
    tong = 0.0
    dat = 0.0
    viec_sua: list[str] = []
    for khoa, b in sorted(kho.get("bai_hoc", {}).items()):
        if b.get("loai") != "dac-trung" or float(b.get("do_tin_cay", 0)) < nguong_tin_cay:
            continue
        w = float(b["do_tin_cay"])
        if w <= 0:
            continue
        gia_tri = float(dt.get(b["dac_trung"], 0))
        nguong = float(b["nguong"])
        ok = gia_tri >= nguong if b["huong"] == ">=" else gia_tri <= nguong
        tong += w
        if ok:
            dat += w
        else:
            ky_hieu = "≥" if b["huong"] == ">=" else "≤"
            viec_sua.append(
                f"{TEN_DAC_TRUNG.get(b['dac_trung'], b['dac_trung'])}: đang {gia_tri:g}, cần {ky_hieu} {nguong:g}"
            )
    diem = round(100 * dat / tong) if tong else 100
    rui_ro = "thap" if diem >= 80 else ("vua" if diem >= 50 else "cao")
    return {
        "diem": diem,
        "rui_ro": rui_ro,
        "viec_can_sua": viec_sua,
        "dac_trung": dt,
        "so_luat": sum(1 for b in kho.get("bai_hoc", {}).values() if b.get("loai") == "dac-trung"),
        "ghi_chu": "" if tong else "Kho tri thức chưa có luật đặc trưng; chưa chấm được.",
    }
