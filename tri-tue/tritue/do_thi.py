"""Dựng/cập nhật đồ thị tri thức Graphify (chỉ AST, không gọi LLM) để agent tra thay vì đọc nguyên tệp."""
# @spec FR-009
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def lenh_graphify(goc: Path) -> list[str]:
    exe = shutil.which("graphify") or "graphify"
    return [exe, "update", str(Path(goc).resolve())]


def dung_do_thi(goc: Path, thu: bool = False, gioi_han_giay: int = 900) -> tuple[int, str]:
    """Trả (mã thoát, thông điệp). Ở chế độ thử chỉ trả câu lệnh sẽ chạy."""
    lenh = lenh_graphify(goc)
    if thu:
        return 0, " ".join(lenh)
    if shutil.which("graphify") is None:
        return 2, "Chưa cài graphify (pip install graphifyy). Lệnh cần chạy: " + " ".join(lenh)
    try:
        kq = subprocess.run(lenh, cwd=str(goc), capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=gioi_han_giay)
    except subprocess.TimeoutExpired:
        return 1, f"graphify quá {gioi_han_giay} giây"
    return kq.returncode, (kq.stdout + kq.stderr).strip()[-3000:]
