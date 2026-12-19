"""Gán nhãn kết quả và phân nhóm lý do trượt."""
# @spec FR-003
from __future__ import annotations

from .dac_trung import chuan_hoa
from .thu_thap import BanGhi

NHOM_LY_DO = ("hinh-lech", "qua-ngan", "trung-de-tai", "nhac", "am-thanh", "khac")
# Nhóm lỗi phát sinh lúc dựng, không do kịch bản: không dùng để học đặc trưng kịch bản, không đưa vào gợi ý writer.
NHOM_KHONG_DO_KICH_BAN = {"am-thanh"}


def phan_nhom_ly_do(van_ban: str) -> str:
    t = chuan_hoa(van_ban)
    if not t:
        return ""
    if t.startswith("trung") or "da co video" in t or "trung de tai" in t:
        return "trung-de-tai"
    if "nhac" in t or "content id" in t or "ban quyen" in t:
        return "nhac"
    if any(k in t for k in ("qua ngan", "thieu tu", "do dai", "thoi luong", "8:15", "8:00", "duoi 8")):
        return "qua-ngan"
    if any(k in t for k in ("hinh khop", "hinh lech", "khop loi", "khop hinh", "dung dia danh", "storyboard", "khong co canh")):
        return "hinh-lech"
    return "khac"


def nhan_tu_bao_cao(ket_luan: str) -> tuple[str, str] | None:
    t = chuan_hoa(ket_luan)
    if not t:
        return None
    if "gui duoc" in t and "khong" not in t:
        return ("dat", "")
    if "can xem" in t:
        if "am thanh loi" in t:
            return ("can-xem", "am-thanh")
        return ("can-xem", "hinh-lech" if "hinh" in t else "khac")
    if "khong gui" in t:
        nhom = phan_nhom_ly_do(ket_luan)
        if nhom in ("", "khac") and "hinh" in t:
            nhom = "hinh-lech"
        return ("truot", nhom or "khac")
    return None


def gan_nhan(ban_ghi: BanGhi) -> tuple[str, str]:
    """Trả (ket_qua, nhom_ly_do). Báo cáo dựng là bằng chứng mới nhất nên được ưu tiên."""
    tu_bao_cao = nhan_tu_bao_cao(ban_ghi.ket_luan_bao_cao)
    if tu_bao_cao:
        return tu_bao_cao
    if ban_ghi.ly_do:
        nhom = phan_nhom_ly_do(ban_ghi.ly_do)
        return ("trung", nhom) if nhom == "trung-de-tai" else ("truot", nhom)
    if ban_ghi.nguon == "da-dung":
        return ("dat", "")  # đã qua cổng hình (storyboard) và được dựng
    return ("truot", "khac")  # tạm dừng không rõ lý do


def nhan_van_ban(van_ban: str, la_bao_cao: bool = False) -> tuple[str, str]:
    """Tiện ích: gán nhãn trực tiếp từ một chuỗi lý do hoặc kết luận báo cáo."""
    if la_bao_cao:
        return nhan_tu_bao_cao(van_ban) or ("truot", "khac")
    return gan_nhan(BanGhi(ma="", nguon="tam-dung", ly_do=van_ban))
