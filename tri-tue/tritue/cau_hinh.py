"""Cấu hình và kiểm tra an toàn đường dẫn."""
# @spec FR-007, NFR-001, NFR-002
from __future__ import annotations

import json
import os
from pathlib import Path

GOC_REPO = Path(__file__).resolve().parent.parent

MAC_DINH = {
    # Windows (máy media) thấy NAS ở ổ Z:, Mac mini gắn NAS ở /Volumes/NAS_DATA.
    "du_lieu": "Z:/KENH_YTB_DIA_DANH" if os.name == "nt" else "/Volumes/NAS_DATA/KENH_YTB_DIA_DANH",
    "dau_ra": str(GOC_REPO / "tri-tue-out"),
    "nguong_tin_cay": 0.6,
    "ngan_sach_ky_tu": 1200,
    "ollama": {
        "bat": False,
        "url": "http://localhost:11434",
        "model": "qwen3:8b",
        "gioi_han_giay": 20,
    },
}


def doc_cau_hinh(tep: Path | None = None, ghi_de: dict | None = None) -> dict:
    """Ghép cấu hình mặc định, tệp `tri-tue.json` (nếu có) và giá trị ghi đè từ CLI."""
    cau_hinh = json.loads(json.dumps(MAC_DINH))
    tep = tep or (GOC_REPO / "tri-tue.json")
    if tep.is_file():
        tu_tep = json.loads(tep.read_text(encoding="utf-8"))
        ollama = {**cau_hinh["ollama"], **tu_tep.pop("ollama", {})}
        cau_hinh.update(tu_tep)
        cau_hinh["ollama"] = ollama
    for khoa, gia_tri in (ghi_de or {}).items():
        if gia_tri is not None:
            cau_hinh[khoa] = gia_tri
    return cau_hinh


def kiem_dau_ra(du_lieu: Path, dau_ra: Path) -> None:
    """NFR-001: không cho phép thư mục đầu ra nằm trong thư mục dữ liệu kênh."""
    du_lieu = du_lieu.resolve()
    dau_ra = dau_ra.resolve()
    if dau_ra == du_lieu or du_lieu in dau_ra.parents:
        raise ValueError(f"Thư mục đầu ra {dau_ra} nằm trong thư mục dữ liệu {du_lieu}; không được ghi vào dữ liệu kênh.")
