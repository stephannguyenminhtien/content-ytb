"""Standard NAS folder tree (anh 17/12): create missing branches, describe the tree, find misplaced/misnamed files.

The tree lives in one file, config/cay-thu-muc.yaml. Nothing here moves or deletes data."""
from __future__ import annotations

import datetime as dt
import fnmatch
import re
from pathlib import Path

import yaml

CFG = Path(__file__).resolve().parents[1] / "config" / "cay-thu-muc.yaml"


def load() -> dict:
    return yaml.safe_load(CFG.read_text(encoding="utf-8"))


def ensure_tree(root: Path) -> list[str]:
    made = []
    for n in load()["nhanh"]:
        if n.get("loai") == "tep" or "*" in n["duong_dan"]:
            continue
        for sub in [n["duong_dan"]] + [f"{n['duong_dan']}/{c}" for c in n.get("con", [])]:
            p = root / sub
            if not p.exists():
                p.mkdir(parents=True, exist_ok=True)
                made.append(sub)
    return made


def describe(root: Path) -> str:
    lines = [f"# Cấu trúc thư mục kênh YTB địa danh", "",
             f"Máy tự viết lại lúc {dt.datetime.now():%Y-%m-%d %H:%M} từ `config/cay-thu-muc.yaml`. "
             "Mac mini chỉ giữ mã, cấu hình, khoá, dịch vụ và tệp tạm của tập đang dựng; mọi dữ liệu nằm ở đây.", "",
             "| Đường dẫn | Mục đích | Quy ước tên bên trong |", "|---|---|---|"]
    for n in load()["nhanh"]:
        lines.append(f"| `{n['duong_dan']}` | {n.get('muc_dich', '')} | `{n.get('ten', '')}` |")
    text = "\n".join(lines) + "\n"
    (root / "CAU-TRUC-THU-MUC.md").write_text(text, encoding="utf-8")
    return text


def check(root: Path, limit: int = 40) -> list[str]:
    """Entries that do not match the naming rule of the branch they sit in."""
    bad = []
    for n in load()["nhanh"]:
        rule = n.get("ten")
        if not rule:
            continue
        rx = re.compile(rule)
        dirs = [root / n["duong_dan"]] if "*" not in n["duong_dan"] else \
            [p for p in root.glob(n["duong_dan"]) if p.is_dir()]
        for d in dirs:
            if not d.is_dir():
                continue
            for e in d.iterdir():
                if e.name.startswith(".") or fnmatch.fnmatch(e.name, "._*"):
                    continue
                if not rx.match(e.name):
                    bad.append(str(e.relative_to(root)))
                    if len(bad) >= limit:
                        return bad
    return bad
