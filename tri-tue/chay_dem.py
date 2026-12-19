"""Vòng tự học hằng đêm (launchd vn.contentytb.tritue.hocdem, 02:30): kiểm NAS → học → chép gợi ý cho đội viết.

- NAS không trả lời trong 30 giây thì bỏ lượt (ghi nhật ký, thoát 0) — không chờ, không chuyển sang Mac.
- Mỗi bước có giới hạn giờ (học 40 phút, chép 5 phút); quá giờ thì dừng bước đó, bỏ lượt.
- Học xong mới chép; học lỗi thì giữ nguyên gợi ý cũ trên NAS. Không đụng đội viết/dựng: chỉ đọc dữ liệu kênh,
  chỉ ghi vào SDD_SYSTEM/tri-tue-out và 00_TRI_NAO/Tu-duy. Một lúc chỉ một lượt (khóa tệp).
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

GOC = Path(__file__).resolve().parent
KHOA = Path.home() / "DIA_DANH_STUDIO" / "logs" / "tri-tue-hoc-dem.lock"


def ghi(msg: str) -> None:
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def nas_song(thu_muc: Path, giay: float = 30) -> bool:
    kq = {"ok": False}

    def _thu() -> None:
        try:
            kq["ok"] = thu_muc.is_dir() and any(True for _ in thu_muc.iterdir())
        except OSError:
            kq["ok"] = False

    t = threading.Thread(target=_thu, daemon=True)
    t.start()
    t.join(giay)
    return (not t.is_alive()) and kq["ok"]


def chay(lenh: list[str], gioi_han: int) -> int:
    try:
        kq = subprocess.run([sys.executable, "-m", "tritue", *lenh], cwd=GOC, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=gioi_han)
    except subprocess.TimeoutExpired:
        ghi(f"  {' '.join(lenh)}: quá {gioi_han // 60} phút, dừng bước này")
        return 124
    for dong in (kq.stdout + kq.stderr).strip().splitlines():
        ghi(f"  {dong}")
    return kq.returncode


def main() -> int:
    KHOA.parent.mkdir(parents=True, exist_ok=True)
    fh = KHOA.open("w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        ghi("BỎ LƯỢT: lượt trước còn đang chạy")
        return 0
    cau_hinh = json.loads((GOC / "tri-tue.json").read_text(encoding="utf-8"))
    du_lieu, dau_ra = Path(cau_hinh["du_lieu"]), Path(cau_hinh["dau_ra"])
    if not (nas_song(du_lieu) and nas_song(dau_ra.parent)):
        ghi(f"BỎ LƯỢT: NAS không trả lời trong 30 giây ({du_lieu})")
        return 0
    ghi("BẮT ĐẦU học")
    if chay(["hoc"], 40 * 60) != 0:
        ghi("BỎ LƯỢT: học lỗi, giữ nguyên gợi ý cũ cho đội viết")
        return 0
    ma = chay(["noi"], 5 * 60)
    ghi("XONG" if ma == 0 else "LỖI khi chép gợi ý (gợi ý cũ vẫn còn)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
