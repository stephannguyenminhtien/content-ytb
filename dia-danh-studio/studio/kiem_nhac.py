"""Music licence gate (anh 17/12, after YouTube Content ID claimed a CC BY Jamendo track).

A track may be used only if GHI-CONG-NHAC.txt in its library lists it with source, licence and URL, it is not on the
ban list (_cam/LY-DO.txt) and its source is on the safe list:
  - licence CC0 / public domain (any source), or
  - source YouTube Audio Library (line contains 'youtube.com/audiolibrary' or 'YouTube Audio Library'), or
  - made by us (line contains 'tu-tao').
Jamendo and other CC BY tracks are blocked: their artists are often in a collecting society (BMI, ASCAP, SACEM)
and Content ID claims them even when the CC licence is valid.

Credit line format: <mood>/<file> | "<title>" by <artist> | <licence> | <url>
"""
from __future__ import annotations

from pathlib import Path

EXTS = (".mp3", ".wav", ".m4a", ".ogg")
SAFE_LICENCES = ("cc0", "public domain", "pdm", "pd-")


def _credits(base: Path) -> dict[str, str]:
    f = base / "GHI-CONG-NHAC.txt"
    rows = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    return {r.split("|")[0].strip(): r for r in rows if r.count("|") >= 3}


def _banned(base: Path) -> set[str]:
    f = base / "_cam" / "LY-DO.txt"
    rows = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    return {r.split("|")[0].strip() for r in rows if r.strip()}


def verdict(base: Path, track: Path, credits: dict | None = None, banned: set | None = None) -> tuple[bool, str]:
    credits = _credits(base) if credits is None else credits
    banned = _banned(base) if banned is None else banned
    rel = "/".join(track.parts[-2:])
    if track.parent.name == "_cam" or track.name in banned:
        return False, "nằm trong danh sách cấm"
    row = credits.get(rel)
    if not row:
        return False, "không có dòng ghi công (nguồn, giấy phép, link)"
    parts = [x.strip() for x in row.split("|")]
    lic, url, low = parts[2].lower(), parts[3], row.lower()
    if not url.startswith("http"):
        return False, "thiếu link nguồn"
    if any(x in lic for x in SAFE_LICENCES):
        return True, f"giấy phép {parts[2]}"
    if "youtube.com/audiolibrary" in low or "youtube audio library" in low:
        return True, "YouTube Audio Library"
    if "tu-tao" in low:
        return True, "nhạc tự tạo"
    if "jamendo" in low:
        return False, f"Jamendo {parts[2]}: nghệ sĩ có thể thuộc hội bản quyền, dễ bị Content ID"
    return False, f"giấy phép {parts[2]} không thuộc danh sách an toàn"


def safe_tracks(base: Path) -> list[Path]:
    credits, banned = _credits(base), _banned(base)
    return [p for p in base.glob("*/*") if p.suffix.lower() in EXTS and p.stat().st_size > 300_000
            and verdict(base, p, credits, banned)[0]]


def report(base: Path) -> tuple[int, list[str]]:
    """(number of safe tracks, one line per blocked track)."""
    credits, banned = _credits(base), _banned(base)
    ok, bad = 0, []
    for p in sorted(base.glob("*/*")):
        if p.suffix.lower() not in EXTS or p.parent.name == "_cam":
            continue
        good, why = verdict(base, p, credits, banned)
        if good:
            ok += 1
        else:
            bad.append(f"{p.parent.name}/{p.name}: {why}")
    return ok, bad
