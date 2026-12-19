"""Build the SFX library (anh 18/12: no background music, voice + SFX only).

Source: BigSoundBank.com by Joseph Sardin — CC0 1.0, free for commercial use, no attribution required, and the
author states free sounds are not registered in Content ID (https://bigsoundbank.com/licenses.html).
Each sound page is checked for "CC0 (public domain): Free and royalty-free" before the file is kept.

Usage: .venv/bin/python tools/tai_kho_sfx.py <list.json from a category listing> [extra ids...]
Writes <paths.sfx>/<CAT>/<id>.mp3, danh-muc.json and GHI-CONG-SFX.txt. Re-running skips files already there.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio.common import load_settings  # noqa: E402

KEEP = {"AMB", "WATR", "BELL", "TRN", "RAIN", "FIRE", "CRWD", "BIRD", "BOAT", "AIR", "SWSH", "DSGN"}
# nothing musical (Content ID risk), nothing that does not fit a travel documentary
SKIP_WORDS = ("batucada", "music", "song", "sing", "drum", "guitar", "piano", "radio", "tv ", "television",
              "apartment", "house", "industry", "workshop", "technical", "chainsaw", "office", "toilet", "kitchen",
              "football", "playground", "school", "henhouse", "gun", "scream", "fart")
UA = {"User-Agent": "Mozilla/5.0 (sfx-library; small studio)"}
CC0_MARK = "CC0 (public domain): Free and royalty-free"


def get(url: str, binary: bool = False):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            print("thử lại", url, e, flush=True)
            time.sleep(5 * (k + 1))
    return None


def duration(p: Path) -> float:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        return round(float(out), 2)
    except (ValueError, subprocess.SubprocessError):
        return 0.0


def main(listing: str, extra: list[str]) -> None:
    base = Path(load_settings()["paths"]["sfx"])
    base.mkdir(parents=True, exist_ok=True)
    rows = [r for r in json.load(open(listing, encoding="utf-8")) if r["cat"] in KEEP]
    rows += [{"id": i, "cat": "SWSH", "title": "Whoosh", "page": "", "text": ""} for i in extra]
    cat_f = base / "danh-muc.json"
    done = {r["id"]: r for r in (json.loads(cat_f.read_text(encoding="utf-8")) if cat_f.exists() else [])}
    for n, r in enumerate(rows, 1):
        if r["id"] in done:
            continue
        low = " " + re.sub(r"[^a-z]+", " ", f"{r['title']} {r.get('text', '')}".lower()) + " "
        if any(f" {w.strip()} " in low for w in SKIP_WORDS):
            print("bỏ (không hợp)", r["id"], r["title"], flush=True)
            continue
        page = r.get("page") or ""
        html = get(page) if page else get(f"https://bigsoundbank.com/search?q={r['id']}")
        time.sleep(1.5)
        if not html or CC0_MARK not in html:
            print("bỏ (không thấy CC0)", r["id"], r["title"], flush=True)
            continue
        if not page:
            m = re.search(rf"href='/([^']+-s{r['id']}\.html)'", html)
            page = "https://bigsoundbank.com/" + m.group(1) if m else ""
        data = get(f"https://bigsoundbank.com/UPLOAD/mp3/{r['id']}.mp3", binary=True)
        time.sleep(1.0)
        if not data or len(data) < 2000:
            print("bỏ (tải lỗi)", r["id"], flush=True)
            continue
        f = base / r["cat"] / f"{r['id']}.mp3"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        done[r["id"]] = {"id": r["id"], "file": f"{r['cat']}/{r['id']}.mp3", "cat": r["cat"], "title": r["title"],
                         "text": r.get("text", "")[:300], "duration": duration(f), "license": "CC0 1.0",
                         "author": "Joseph Sardin / BigSoundBank.com", "page": page}
        print(f"{n}/{len(rows)} {r['cat']} {r['id']} {r['title']} {done[r['id']]['duration']}s", flush=True)
        if n % 10 == 0:
            cat_f.write_text(json.dumps(list(done.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    cat_f.write_text(json.dumps(list(done.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    (base / "GHI-CONG-SFX.txt").write_text(
        "Kho hiệu ứng + nền âm. Nguồn: BigSoundBank.com (Joseph Sardin), giấy phép CC0 1.0 — dùng thương mại, "
        "không bắt buộc ghi công; tác giả không đăng ký Content ID (https://bigsoundbank.com/licenses.html).\n"
        "Ghi công tự nguyện: Additional sounds: Joseph SARDIN - BigSoundBank.com\n\n"
        + "\n".join(f"{v['file']} | \"{v['title']}\" | {v['license']} | {v['page']}" for v in done.values()) + "\n",
        encoding="utf-8")
    print("XONG", len(done), "tệp", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
