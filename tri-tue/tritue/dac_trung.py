"""Rút đặc trưng định lượng từ kịch bản JSON."""
# @spec FR-002
from __future__ import annotations

import re
import unicodedata

DAC_TRUNG_SO = (
    "so_tu",
    "so_cau",
    "ti_le_cum_3",
    "ti_le_truy_van_co_ten",
    "so_du_kien_co_nguon",
    "co_why_watch",
    "do_dai_tieu_de",
    "tieu_de_co_so",
)

TEN_DAC_TRUNG = {
    "so_tu": "số từ lời đọc",
    "so_cau": "số câu",
    "ti_le_cum_3": "tỉ lệ câu có cụm ≥ 3 cảnh",
    "ti_le_truy_van_co_ten": "tỉ lệ câu có truy vấn cảnh nêu tên nơi",
    "so_du_kien_co_nguon": "số dữ kiện có nguồn",
    "co_why_watch": "có lý do để xem (why_watch)",
    "do_dai_tieu_de": "độ dài tiêu đề (ký tự)",
    "tieu_de_co_so": "tiêu đề có con số",
}

TU_CHUNG = {"great", "the", "of", "and", "mount", "lake", "city", "national", "park", "tower", "old", "new", "san", "saint"}


def chuan_hoa(chuoi: str) -> str:
    """Chữ thường, bỏ dấu, gom khoảng trắng."""
    chuoi = unicodedata.normalize("NFKD", chuoi or "")
    chuoi = "".join(c for c in chuoi if not unicodedata.combining(c)).replace("đ", "d").replace("Đ", "d")
    return re.sub(r"\s+", " ", chuoi.lower()).strip()


def tu_khoa_dia_danh(kich_ban: dict) -> set[str]:
    meta = kich_ban.get("meta") or {}
    ten = meta.get("landmark") or kich_ban.get("main_entity") or ""
    tu = set(re.findall(r"[a-z0-9]+", chuan_hoa(str(ten))))
    co_nghia = {t for t in tu if len(t) >= 4 and t not in TU_CHUNG}
    return co_nghia or {t for t in tu if t not in TU_CHUNG} or tu


def cac_cau(kich_ban: dict) -> list[dict]:
    cau: list[dict] = []
    for doan in kich_ban.get("segments") or []:
        if isinstance(doan, dict):
            cau.extend(b for b in doan.get("beats") or [] if isinstance(b, dict))
    return cau


def _truy_van(cau: dict) -> list[str]:
    tv = [str(cau.get("query") or "")]
    for canh in cau.get("cluster") or []:
        if isinstance(canh, dict):
            tv.append(str(canh.get("query") or ""))
    return [chuan_hoa(t) for t in tv if t]


def rut_dac_trung(kich_ban: dict) -> dict:
    cau = cac_cau(kich_ban)
    so_cau = len(cau)
    tu_khoa = tu_khoa_dia_danh(kich_ban)
    so_tu = sum(len(str(c.get("text") or "").split()) for c in cau)
    cum_3 = sum(1 for c in cau if len(c.get("cluster") or []) >= 3)
    co_ten = 0
    for c in cau:
        tu_trong_tv = set()
        for tv in _truy_van(c):
            tu_trong_tv.update(re.findall(r"[a-z0-9]+", tv))
        if tu_khoa and tu_khoa & tu_trong_tv:
            co_ten += 1
    du_kien = [f for f in kich_ban.get("facts") or [] if isinstance(f, dict)]
    co_nguon = sum(1 for f in du_kien if f.get("source_url") or f.get("source_name"))
    tieu_de = str(kich_ban.get("title") or "")
    meta = kich_ban.get("meta") or {}
    return {
        "so_tu": so_tu,
        "so_cau": so_cau,
        "ti_le_cum_3": round(cum_3 / so_cau, 4) if so_cau else 0.0,
        "ti_le_truy_van_co_ten": round(co_ten / so_cau, 4) if so_cau else 0.0,
        "so_du_kien_co_nguon": co_nguon,
        "co_why_watch": 1 if str(kich_ban.get("why_watch") or "").strip() else 0,
        "do_dai_tieu_de": len(tieu_de),
        "tieu_de_co_so": 1 if re.search(r"\d", tieu_de) else 0,
        "kenh": str(meta.get("channel") or ""),
        "thi_truong": str(meta.get("market") or ""),
    }
