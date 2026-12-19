"""Write kich-ban.vi.json for a built episode whose Vietnamese script is missing or no longer matches the picture
(anh 18/12: grand-canyon-winter VI track failed, 'hình 75 / lời 80'). Local model only (Ollama), no paid AI.

Translates the English narration beat by beat (same beat count as video_timeline.json), then run
tools/lam_lai_vi.py <kenh>/<thu-muc> to mix the Vietnamese track.
Usage: .venv/bin/python tools/dich_lai_vi.py before-you-visit/2026-12-16_grand-canyon-winter
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os  # noqa: E402

os.environ.setdefault("AI_LOCAL", "1")
from studio.common import load_env, path_of  # noqa: E402

SYS = ("You translate English documentary narration into natural spoken Vietnamese for a travel YouTube channel. "
       "Keep every number, name and fact exactly. Keep each line about as long as the English (it is read over the "
       "same picture). Proper names: Vietnamese spelling if common, else keep the original. Vietnamese letters only, "
       "never Chinese characters. Return exactly one Vietnamese line per English line, same order.")
SCHEMA = {"type": "object", "properties": {"vi": {"type": "array", "items": {"type": "string"}}}, "required": ["vi"]}
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def main(rel: str) -> None:
    load_env()
    from studio import ai_gemini
    f = path_of("output") / "KENH" / rel
    script = json.loads((f / "script.json").read_text(encoding="utf-8"))
    tl = json.loads((f / "video_timeline.json").read_text(encoding="utf-8"))["beats"]
    beats = [b for g in script["segments"] for b in g["beats"]]
    if len(beats) != len(tl):
        raise SystemExit(f"script.json có {len(beats)} câu, hình có {len(tl)}: không khớp, không dịch")
    en = [b["text"] for b in beats]
    out: list[str] = []
    for i in range(0, len(en), 12):
        chunk = en[i:i + 12]
        for _ in range(3):
            res = ai_gemini.ask_local(SYS, "\n".join(f"{k + 1}. {t}" for k, t in enumerate(chunk)), SCHEMA, 4000)
            vi = [re.sub(r"^\s*\d+[.)]\s*", "", s).strip() for s in res.get("vi", [])]
            if len(vi) == len(chunk) and all(vi) and not any(CJK.search(s) for s in vi):
                break
        else:
            raise SystemExit(f"Không dịch được câu {i + 1}–{i + len(chunk)}")
        out += vi
        print(f"dịch {len(out)}/{len(en)}", flush=True)
    vi_script = copy.deepcopy(script)
    k = 0
    for g in vi_script["segments"]:
        for b in g["beats"]:
            b["text"] = out[k]
            k += 1
    (f / "kich-ban.vi.json").write_text(json.dumps(vi_script, ensure_ascii=False, indent=1), encoding="utf-8")
    print("XONG", f / "kich-ban.vi.json", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
