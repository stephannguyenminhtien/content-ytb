"""Nối đội viết với trí tuệ nội dung tự học (tri-tue/, spec 001 + 002).

Đọc bài học đã rút từ kết quả sản xuất (`python -m tritue noi` chép vào NAS `00_TRI_NAO/Tu-duy/`) để thêm vào
lời nhắn viết kịch bản. Không bao giờ làm hỏng đội viết: NAS treo/thiếu tệp/lỗi đọc thì trả chuỗi rỗng.
Tắt bằng biến môi trường TRI_TUE_TAT=1. Đổi thư mục bằng TRI_TUE_DIR.
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path

TU_DUY = ("00_TRI_NAO", "Tu-duy")  # nơi `python -m tritue noi` chép tệp, dưới gốc dữ liệu dự án trên NAS
GIOI_HAN_KY_TU = 1500
GIOI_HAN_GIAY = 10.0


def thu_muc() -> Path:
    """TRI_TUE_DIR nếu có; nếu không thì gốc NAS của dự án chính (config/du-an.yaml). Đội viết có thể đang lưu tạm
    ở chỗ khác (du-an.doi-viet-local.yaml), nhưng bài học luôn nằm trên NAS thật."""
    if os.environ.get("TRI_TUE_DIR"):
        return Path(os.environ["TRI_TUE_DIR"])
    from studio import du_an
    goc_nas = du_an._resolve(du_an.load(du_an.ROOT / "config" / "du-an.yaml"))["NAS"]
    return goc_nas.joinpath(*TU_DUY)


def _doc_co_han(tep: Path, giay: float) -> str | None:
    """Đọc tệp trong luồng phụ để một NAS treo không giữ đội viết lại quá `giay` giây."""
    kq: dict[str, str | None] = {"v": None}

    def _doc() -> None:
        try:
            if tep.is_file():
                kq["v"] = tep.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            kq["v"] = None

    t = threading.Thread(target=_doc, daemon=True)
    t.start()
    t.join(giay)
    return None if t.is_alive() else kq["v"]


def goi_y_writer(kenh: str = "", goc: Path | None = None, gioi_han: int = GIOI_HAN_KY_TU,
                 giay: float = GIOI_HAN_GIAY) -> tuple[str, str]:
    """Trả (văn bản gợi ý, tên tệp đã dùng). Ưu tiên tệp riêng của kênh, sau đó tệp chung; ("", "") nếu không có."""
    if os.environ.get("TRI_TUE_TAT") == "1":
        return "", ""
    goc = goc or thu_muc()
    ten_kenh = re.sub(r"[^a-z0-9-]", "", (kenh or "").lower())
    ung_vien = ([f"goi-y-writer-{ten_kenh}.txt"] if ten_kenh else []) + ["goi-y-writer.txt"]
    for ten in ung_vien:
        noi_dung = _doc_co_han(goc / ten, giay)
        if noi_dung and noi_dung.strip():
            noi_dung = noi_dung.strip()
            if len(noi_dung) > gioi_han:  # cắt ở cuối dòng gần nhất, không cắt giữa bài học
                noi_dung = noi_dung[:gioi_han].rsplit("\n", 1)[0]
            return noi_dung, ten
    return "", ""


def khoi_nhan(kenh: str = "", **kw) -> tuple[str, str]:
    """Khối chèn vào lời nhắn viết kịch bản (tiếng Anh dẫn, bài học tiếng Việt giữ nguyên số liệu)."""
    goi_y, ten = goi_y_writer(kenh, **kw)
    if not goi_y:
        return "", ""
    return ("\n\nLESSONS LEARNED FROM OUR PAST VIDEOS (measured on scripts that passed vs failed the gates; "
            "follow them, they are written in Vietnamese, keep every number):\n" + goi_y + "\n"), ten
