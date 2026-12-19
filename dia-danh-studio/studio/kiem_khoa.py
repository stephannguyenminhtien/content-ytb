"""Cổng khoá: repo chỉ chạy khi người dùng đã nạp ĐỦ khoá của chính họ (KHOA-BAT-BUOC.json ở gốc repo).

Không có khoá mặc định, không có chế độ bỏ qua. Thiếu thì dừng và liệt kê đúng thứ còn thiếu.
Chạy tay: python -m studio.kiem_khoa
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
ENV = GOC / "dia-danh-studio" / ".env"


def _doc_env() -> dict:
    gia_tri = dict(os.environ)
    if ENV.exists():
        for dong in ENV.read_text(encoding="utf-8").splitlines():
            dong = dong.strip()
            if dong and not dong.startswith("#") and "=" in dong:
                k, _, v = dong.partition("=")
                v = v.strip().strip('"').strip("'")
                if v:
                    gia_tri.setdefault(k.strip(), v)
    return gia_tri


def thieu() -> list[str]:
    luat = json.loads((GOC / "KHOA-BAT-BUOC.json").read_text(encoding="utf-8"))
    env = _doc_env()
    ra = []
    for nhom in luat["env"]:
        if not any(env.get(k, "").strip() for k in nhom["mot_trong"]):
            ra.append(f"{nhom['ten']}: điền {' hoặc '.join(nhom['mot_trong'])} trong dia-danh-studio/.env")
    for t in luat["tep"]:
        p = GOC / t["duong_dan"]
        try:
            ok = bool(json.loads(p.read_text(encoding="utf-8")).get(t["khoa"]))
        except (OSError, ValueError):
            ok = False
        if not ok:
            ra.append(f"{t['ten']}: cần tệp {t['duong_dan']} (mục \"{t['khoa']}\")")
    return ra


def bat_buoc() -> None:
    con_thieu = thieu()
    if con_thieu:
        sys.stderr.write("⛔ Chưa nạp đủ khoá, công cụ không chạy. Còn thiếu:\n  - " + "\n  - ".join(con_thieu)
                         + "\nXem HUONG-DAN-THEM-DU-AN.md, mục 'Nạp khoá'.\n")
        raise SystemExit(78)


if __name__ == "__main__":
    con = thieu()
    print("✅ Đủ khoá." if not con else "Còn thiếu:\n  - " + "\n  - ".join(con))
    sys.exit(0 if not con else 78)
