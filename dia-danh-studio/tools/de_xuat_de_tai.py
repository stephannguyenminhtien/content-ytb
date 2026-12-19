"""Footage-first topic proposals (no Claude): Gemini suggests places + angles for each channel, then only places
with enough REAL clips that name the place (tools/kiem_hinh.du_canh) are added to data/de-tai.json.

  python tools/de_xuat_de_tai.py [--moi-kenh 2]
Called by the writer (tools/day_chuyen.py) whenever its topic list runs empty.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from studio.common import load_env, log, path_of  # noqa: E402

PREFIX = {"before-you-visit": "byv", "worth-it": "wi", "skip-this": "st", "before-its-gone": "big", "then-now": "tn",
          "how-built": "hb", "how-nature": "hn", "hidden-sea": "hsa", "tourists-miss": "tm"}
SCHEMA = {"type": "object", "properties": {"ideas": {"type": "array", "items": {"type": "object", "properties": {
    "channel": {"type": "string"}, "place": {"type": "string"}, "country": {"type": "string"},
    "angle": {"type": "string"}}, "required": ["channel", "place", "country", "angle"]}}}, "required": ["ideas"]}


def propose(per_channel: int = 2, ideas_per_channel: int = 0) -> list[dict]:
    """Ask Gemini channel by channel (smaller answers, fewer failures), keep places with enough named real clips."""
    from day_chuyen import CHANNELS
    from kiem_hinh import du_canh
    from studio import ai_gemini
    f = path_of("data") / "de-tai.json"
    added: list[dict] = []
    ask = ideas_per_channel or per_channel * 3
    for ch, (_, style) in CHANNELS.items():
        topics = json.loads(f.read_text(encoding="utf-8"))
        used = {t["place"].lower() for t in topics} | {a["place"].lower() for a in added}
        try:
            res = ai_gemini.ask_json(
                "flash", "You plan YouTube episodes for English-speaking travel audiences. Only real, famous, heavily "
                "filmed places (big cities, iconic landmarks, famous parks, famous streets) so that plenty of real stock "
                "video with people exists. One concrete, specific angle per idea that answers why a viewer must watch.",
                f"Channel {ch}: {style}\nGive {ask} different ideas for this channel. Do not use these places: "
                f"{', '.join(sorted(used))[:2500]}. 'place' must be the common English name only (e.g. 'Kyoto', "
                f"'Santorini', 'Times Square'); 'channel' must be '{ch}'.", SCHEMA, max_tokens=12000)
        except BaseException as e:  # noqa: BLE001  (quota): keep what we have
            log(f"Đề xuất {ch}: Gemini lỗi ({str(e)[:120]})")
            continue
        got = 0
        for idea in res.get("ideas", []):
            place = (idea.get("place") or "").strip()
            if not place or place.lower() in used or got >= per_channel:
                continue
            used.add(place.lower())
            fc = du_canh(place, idea.get("country", ""))
            log(f"Đề xuất {ch} · {place}: {fc['clips']} clip, {fc['people']} có người → {'NHẬN' if fc['ok'] else 'bỏ'}")
            if not fc["ok"]:
                continue
            tid = f"{PREFIX.get(ch, 'x')}-{re.sub(r'[^a-z0-9]+', '-', place.lower()).strip('-')}"
            t = {"id": tid, "channel": ch, "place": place, "angle": idea["angle"], "country": idea.get("country", ""),
                 "trang_thai": "cho", "nguon": "tu-de-xuat", "canh": fc}
            added.append(t)
            got += 1
            topics = json.loads(f.read_text(encoding="utf-8"))
            if not any(x["id"] == tid for x in topics):
                topics.append(t)
                f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
    return added


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--moi-kenh", type=int, default=2)
    ap.add_argument("--hoi", type=int, default=0, help="ideas to ask Gemini per channel")
    a = ap.parse_args()
    for t in propose(a.moi_kenh, a.hoi):
        print(t["id"], t["place"], t["canh"])


if __name__ == "__main__":
    main()
