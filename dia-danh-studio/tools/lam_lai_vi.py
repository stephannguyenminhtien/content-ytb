"""Rebuild the Vietnamese audio track of built episodes with the current fitting rule (anh 17/12: VI out of sync).

Only audio_vi.m4a, subtitles_vi.srt, xem-thu_vi.mp4 and the VI phone copy are rewritten; video.mp4 is not touched.
Usage: .venv/bin/python tools/lam_lai_vi.py before-you-visit/2026-12-17_byv-venice ...
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio.common import get_channel, load_env, path_of  # noqa: E402


def main(folders: list[str]) -> None:
    load_env()
    from studio import am_thanh_phu, du_an, style_v2, voice
    for rel in folders:
        f = path_of("output") / "KENH" / rel
        vi_file = f / "kich-ban.vi.json"
        if not vi_file.exists():
            print(f"BỎ QUA {rel}: không có kich-ban.vi.json", flush=True)
            continue
        meta = json.loads((f / "script.json").read_text(encoding="utf-8"))["meta"]
        vi = json.loads(vi_file.read_text(encoding="utf-8"))
        t = [b["text"] for g in vi["segments"] for b in g["beats"]]
        w = du_an.home("_work", f"vi-lai-{f.name}")
        try:
            r = am_thanh_phu.build_track(f / "video.mp4", f / "video_timeline.json", t,
                                         voice.voice_for(get_channel(meta["channel"]), "vi"), "vi", w)
            slug = meta.get("slug") or f.name
            style_v2.phone_copy(f / "xem-thu_vi.mp4", f / "xem-tren-dien-thoai" / f"{slug}-vi-gui-nhanh.mp4",
                                max_mb=18, height=480)
            print(f"XONG {rel}: {r['audio_seconds']:.1f}s / hình {r['video_seconds']:.1f}s, tràn {r['overflow']}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"LỖI {rel}: {e}", flush=True)
        finally:
            shutil.rmtree(w, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1:])
