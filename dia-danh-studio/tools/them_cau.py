"""Add sourced lines to a queued script, in the EN script and its VI twin at the same place (same beat count, so
the VI track still fits the EN picture). Used when a script is too short for the 8-minute gate.

  python tools/them_cau.py <script.en.json> <additions.json>

additions.json: {"facts": [{"claim", "source_url", "source_name"}],
                 "beats": [{"seg": 2, "at": 5, "en": "...", "vi": "...", "cluster": [{query, source, match, people}],
                            "fx": [...], "fx_vi": [...]}]}
"at" is the beat index inside the segment to insert before (-1 = end). Beats are inserted from last to first so
indexes refer to the ORIGINAL script.
"""
import json
import sys
from pathlib import Path


def insert(script: dict, adds: list[dict], lang: str) -> None:
    order = sorted(range(len(adds)), key=lambda k: (adds[k]["seg"], adds[k]["at"] if adds[k]["at"] >= 0 else 10 ** 6, k), reverse=True)
    for a in (adds[k] for k in order):  # same slot: listed order is kept
        beats = script["segments"][a["seg"]]["beats"]
        cl = a["cluster"]
        nb = {"text": a[lang], "shot_type": a.get("shot", "medium"), "query": cl[0]["query"], "source": cl[0]["source"],
              "match": cl[0].get("match"), "cluster": cl, "overlay": "",
              "fx": a.get("fx", []) if lang == "en" else a.get("fx_vi", a.get("fx", []))}
        beats.insert(len(beats) if a["at"] < 0 else a["at"], nb)


def main():
    en_path, add_path = Path(sys.argv[1]), Path(sys.argv[2])
    add = json.loads(add_path.read_text(encoding="utf-8"))
    en = json.loads(en_path.read_text(encoding="utf-8"))
    vi_path = Path(en["meta"]["vi_script"])
    vi = json.loads(vi_path.read_text(encoding="utf-8"))
    n_en = sum(len(g["beats"]) for g in en["segments"])
    n_vi = sum(len(g["beats"]) for g in vi["segments"])
    if n_en != n_vi or len(en["segments"]) != len(vi["segments"]):
        raise SystemExit(f"EN và VI không khớp số câu ({n_en}/{n_vi}), không sửa")
    insert(en, add["beats"], "en")
    insert(vi, add["beats"], "vi")
    for s in (en, vi):
        s["facts"] = s.get("facts", []) + [{**f, "status": "confirmed"} for f in add.get("facts", [])]
        s.setdefault("shorts", [])
    # shorts pick [seg, beat] pairs: shift indexes after inserted beats
    for s in (en, vi):
        for sh in s["shorts"]:
            for key in ("pick",):
                new = []
                for si, bi in sh.get(key, []):
                    shift = sum(1 for a in add["beats"] if a["seg"] == si and 0 <= a["at"] <= bi)
                    new.append([si, bi + shift])
                sh[key] = new
            if isinstance(sh.get("hook"), dict) and sh["hook"].get("like"):
                si, bi = sh["hook"]["like"]
                sh["hook"]["like"] = [si, bi + sum(1 for a in add["beats"] if a["seg"] == si and 0 <= a["at"] <= bi)]
    en_path.write_text(json.dumps(en, ensure_ascii=False, indent=1), encoding="utf-8")
    vi_path.write_text(json.dumps(vi, ensure_ascii=False, indent=1), encoding="utf-8")
    w = sum(len(b["text"].split()) for g in en["segments"] for b in g["beats"])
    print(f"{en_path.name}: {sum(len(g['beats']) for g in en['segments'])} câu, {w} từ")


if __name__ == "__main__":
    main()
