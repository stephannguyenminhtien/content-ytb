"""Build-queue guard: a script that was already built never goes back into the build queue on its own.

anh 17/12: the same episode was built twice (a copy of the script re-entered kich-ban-cho after it was done).
A script counts as built when
  1. its output folder (meta.out under output/) already holds video.mp4, or
  2. another script with the same slug sits in kich-ban-da-dung and its output folder holds video.mp4.
Rebuilding on purpose stays possible: the Zalo command 'dựng lại tập X' renames the old output to <out>.ban-cu
and moves the script out of kich-ban-da-dung, so neither rule matches any more.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .common import path_of


def _meta(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("meta") or {}
    except Exception:  # noqa: BLE001  (half-written or broken file: not a duplicate, the normal gates handle it)
        return {}


def _has_video(out: str, output: Path) -> bool:
    return bool(out) and (output / out / "video.mp4").exists()


def da_dung(script: Path, data: Path | None = None, output: Path | None = None) -> str:
    """Why this script is already built ('' when it is not)."""
    data = data or path_of("data")
    output = output or path_of("output")
    meta = _meta(script)
    slug = meta.get("slug") or ""
    if _has_video(meta.get("out", ""), output):
        return f"đã có video ở {meta['out']}"
    if not slug:
        return ""
    for old in sorted((data / "kich-ban-da-dung").glob("*.json")):
        if old.resolve() == script.resolve():
            continue
        m = _meta(old)
        if m.get("slug") == slug and _has_video(m.get("out", ""), output):
            return f"tập {slug} đã dựng ({old.name} → {m['out']})"
    return ""


def gac_trung(script: Path, data: Path | None = None, output: Path | None = None) -> str:
    """Move an already-built script to kich-ban-tam-dung with a .LY-DO.txt; return the reason ('' = keep it)."""
    data = data or path_of("data")
    why = da_dung(script, data, output)
    if not why:
        return ""
    park = data / "kich-ban-tam-dung"
    park.mkdir(parents=True, exist_ok=True)
    for ext in (".tai-xong", ".lan-thu"):
        side = script.with_suffix(ext)
        if side.exists():
            shutil.move(str(side), park / side.name)
    shutil.move(str(script), park / script.name)
    (park / (script.stem + ".LY-DO.txt")).write_text(
        f"Trùng: {why}. Không đưa vào hàng dựng lại. Muốn dựng lại có chủ đích: nhắn bot 'dựng lại tập {script.stem}'.\n",
        encoding="utf-8")
    return why
