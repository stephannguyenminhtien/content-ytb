"""Automatic picture checks, so no Claude tokens are spent between "script written" and "video done" (anh 16/12).

1. du_canh(place, country)        footage-first: count real clips that NAME the place before anyone writes a script
2. ra_soat(script)                 storyboard gate + Gemini (free tier) looks at the storyboard tiles: does each
                                   picture fit its line / show the place? → PASS moves the script into the build queue
3. sau_dung(folder)                same look at the finished video's contact sheet → KIEM-TRA-HINH.md (ĐẠT / KHÔNG ĐẠT)

  python tools/kiem_hinh.py du-canh "Golden Gate Bridge" "United States"
  python tools/kiem_hinh.py ra-soat                # promote every script waiting in data/kich-ban-ra-soat
  python tools/kiem_hinh.py sau-dung <output folder>
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import footage  # noqa: E402
from studio.common import load_env, log, path_of  # noqa: E402

PEOPLE = ("people", "person", "man", "woman", "tourist", "crowd", "family", "couple", "walking", "visitor", "girl", "boy",
          "diver", "snorkel", "hiker", "child")
MIN_CLIPS, MIN_PEOPLE = 20, 4          # footage-first thresholds per topic
MIN_FIT = 0.60                         # share of tiles Gemini must judge as fitting
MIN_PLACE = 0.5                        # share of tiles that must show the place itself (unless meta.generic_ok)

SCHEMA = {"type": "object", "properties": {"tiles": {"type": "array", "items": {"type": "object", "properties": {
    "n": {"type": "integer"}, "shows": {"type": "string"}, "fits": {"type": "boolean"}, "place": {"type": "boolean"},
    "note": {"type": "string"}}, "required": ["n", "shows", "fits", "place"]}}}, "required": ["tiles"]}
SYS = ("You are a strict photo editor reviewing a documentary about a specific real place before publication. Each "
       "numbered tile shows one picture; ignore any caption text printed on or under the picture, judge only what the "
       "photo itself shows. For every tile: first write `shows` = what the photo literally shows in a few words. Then "
       "fits = true ONLY if that photo is a reasonable illustration of the narration line given for that number in the "
       "list. Mark fits = false when: it shows a different landmark or a different bridge/building than the one named; "
       "a modern person stands in for a named historical person; it is office, studio, call-centre, airport, desk, "
       "tablet, coins, toys, insects or other stock filler unrelated to the line; or it is a different country or "
       "scenery type than the place. place = the photo plausibly shows the named place itself. Be strict: when in doubt, false.")


def _tokens(place: str) -> list[str]:
    """The whole place name as a phrase (plus an accent-free spelling): 'golden gate' must not match any 'gate'."""
    import unicodedata
    name = re.sub(r"\b(bridge|national park|the)\b", "", place.lower()).strip() or place.lower()
    plain = "".join(c for c in unicodedata.normalize("NFD", name) if unicodedata.category(c) != "Mn").replace("đ", "d")
    return sorted({name, plain})


def du_canh(place: str, country: str = "") -> dict:
    flt = footage.tag_filter(country)
    toks = _tokens(place)
    seen, people = {}, 0
    for q in (place, f"{place} people", f"{place} tourists", f"{place} aerial", f"{place} city", f"{place} street"):
        for c in footage.beat_candidates({"query": q, "source": "stock", "match": toks}, flt):
            if c.get("kind") == "video" and c["id"] not in seen:
                seen[c["id"]] = c
                people += any(re.search(rf"\b{w}", c.get("text", "").lower()) for w in PEOPLE)
    ok = len(seen) >= MIN_CLIPS and people >= MIN_PEOPLE
    return {"place": place, "clips": len(seen), "people": people, "ok": ok}


def _review(image: Path, lines: list[str], place: str, generic_ok: bool = False) -> dict:
    from studio import ai_gemini
    listing = "\n".join(f"{i + 1}. {t[:160]}" for i, t in enumerate(lines))
    res = ai_gemini.ask_json_image("flash", SYS, f"Place: {place}\nNarration by tile number:\n{listing}", SCHEMA, image)
    tiles = {t["n"]: t for t in res.get("tiles", []) if isinstance(t.get("n"), int)}
    judged = [tiles[n] for n in sorted(tiles) if 1 <= n <= len(lines)]
    fit = sum(t["fits"] for t in judged) / max(1, len(judged))
    bad = [(t["n"], t.get("note", "")) for t in judged if not t["fits"]]
    place_share = sum(t["place"] for t in judged) / max(1, len(judged))
    bad += [(t["n"], "không phải " + place + ": " + t.get("shows", "")) for t in judged if t["fits"] and not t["place"]][:0]
    return {"judged": len(judged), "fit": round(fit, 2), "place": round(place_share, 2), "bad": bad,
            "shows": {t["n"]: t.get("shows", "") for t in judged},
            "pass": len(judged) >= 0.6 * len(lines) and fit >= MIN_FIT and (generic_ok or place_share >= MIN_PLACE)}


def _repair(s: dict, bad: list[int]) -> int:
    """Swap the footage plan of beats the reviewer judged off-picture for footage that names the place
    (place + people / street / landmark views), keeping the old plan as a second choice. Returns beats changed."""
    meta = s.get("meta", {})
    place = meta.get("landmark", "") or s.get("main_entity", "")
    toks = _tokens(place)
    views = [f"{place} people", f"{place} street", f"{place} city", f"{place}", f"{place} tourists", f"{place} aerial"]
    n, k = 0, 0
    for g in s["segments"]:
        for b in g["beats"]:
            k += 1
            if k not in bad:
                continue
            q = views[n % len(views)]
            first = {"query": q, "source": "stock", "match": toks, "people": any(w in q for w in ("people", "street", "tourists"))}
            b["cluster"] = [first] + [c for c in (b.get("cluster") or [])[:1]]
            b["query"], b["source"], b["match"] = q, "stock", toks
            n += 1
    return n


def ra_soat_one(sp: Path, repair: bool = True) -> dict:
    from tools import storyboard
    s = json.loads(sp.read_text(encoding="utf-8"))
    meta = s.get("meta", {})
    sb = storyboard.check(sp)
    if sb["status"] != "PASS":
        return {"pass": False, "why": "storyboard: " + "; ".join(sb["fails"])[:400]}
    lines = [b["text"] for g in s["segments"] for b in g["beats"]]
    rows = json.loads((Path(sb["dir"]) / "storyboard.json").read_text(encoding="utf-8"))["beats"]
    if sum(1 for r_ in rows if r_.get("thumb")) < 0.8 * len(rows):
        # thumbnails failed to load (NAS/network): an empty tile is not a bad picture; try again next pass
        raise RuntimeError(f"chỉ {sum(1 for r_ in rows if r_.get('thumb'))}/{len(rows)} ô có ảnh xem trước")
    r = _review(Path(sb["dir"]) / "storyboard.jpg", lines, meta.get("landmark", ""), bool(meta.get("generic_ok")))
    (Path(sb["dir"]) / "RA-SOAT-HINH.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    if not r["pass"] and repair and r["fit"] >= 0.5 and not meta.get("generic_ok"):
        # automatic fix (anh 16/12: tự động fix lỗi): re-plan only the off-picture beats, then review once more
        changed = _repair(s, [n for n, _ in r["bad"]])
        if changed:
            sp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
            import shutil as _sh
            _sh.rmtree(Path(sb["dir"]) / "thumbs", ignore_errors=True)
            log(f"Rà soát {sp.name}: tự sửa {changed} câu lệch hình, rà lại")
            again = ra_soat_one(sp, repair=False)
            again["why"] = f"sau khi tự sửa {changed} câu · " + again["why"]
            return again
    return {"pass": r["pass"], "why": f"hình khớp lời {r['fit']:.0%}, đúng địa danh {r['place']:.0%} ({r['judged']} ô); lệch: {r['bad'][:6]}"}


def ra_soat_all() -> None:
    src, dst, park = (path_of("data") / d for d in ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-tam-dung"))
    dst.mkdir(exist_ok=True)
    park.mkdir(exist_ok=True)
    from studio.hang_cho import gac_trung
    for sp in sorted(src.glob("*.json")):
        why = gac_trung(sp)  # anh 17/12: an episode already built never re-enters the build queue
        if why:
            log(f"Rà soát {sp.name}: TRÙNG → tạm dừng · {why}")
            continue
        try:
            r = ra_soat_one(sp)
        except BaseException as e:  # noqa: BLE001  (Gemini quota, missing key): leave it waiting, try next pass
            log(f"Rà soát {sp.name}: chưa rà được ({type(e).__name__}: {str(e)[:120]})")
            continue
        if r["pass"]:
            shutil.move(str(sp), dst / sp.name)
            log(f"Rà soát {sp.name}: ĐẠT → hàng dựng · {r['why']}")
        else:
            shutil.move(str(sp), park / sp.name)
            (park / (sp.stem + ".LY-DO.txt")).write_text(r["why"], encoding="utf-8")
            log(f"Rà soát {sp.name}: KHÔNG ĐẠT → tạm dừng · {r['why']}")


def sau_dung(folder: Path) -> dict:
    """Look at the finished video's contact sheet (24 sampled frames with their lines)."""
    folder = Path(folder)
    sheet = folder / "contact-sheet.jpg"
    tl = json.loads((folder / "video_timeline.json").read_text(encoding="utf-8"))["beats"]
    s = json.loads((folder / "script.json").read_text(encoding="utf-8"))
    beats = [b for g in s["segments"] for b in g["beats"]]
    total = float(json.loads((folder / "video_mix.json").read_text(encoding="utf-8"))["speech"])
    # contact_sheet samples 24 evenly spaced frames; give the line spoken at each sample time
    lines = []
    for k in range(24):
        t = total * (k + 0.5) / 24
        idx = max([i for i, b in enumerate(tl) if float(b["start"]) <= t] or [0])
        lines.append(beats[min(idx, len(beats) - 1)]["text"])
    r = _review(sheet, lines, s.get("meta", {}).get("landmark", "") or s.get("main_entity", ""),
                bool(s.get("meta", {}).get("generic_ok")))
    ok = r["pass"]
    (folder / "KIEM-TRA-HINH.md").write_text(
        f"# Kiểm tra hình khớp lời (Gemini, tự động)\n\n**{'ĐẠT' if ok else 'KHÔNG ĐẠT'}** · {r['fit']:.0%} khung hình khớp lời · {r['place']:.0%} khung có đúng địa danh\n\n"
        + "\n".join(f"- Khung {n}: {note}" for n, note in r["bad"]) + "\n", encoding="utf-8")
    return r


def main():
    load_env()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ra-soat"
    if cmd == "du-canh":
        print(json.dumps(du_canh(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""), ensure_ascii=False))
    elif cmd == "ra-soat":
        if len(sys.argv) > 2:
            print(json.dumps(ra_soat_one(Path(sys.argv[2])), ensure_ascii=False))
        else:
            ra_soat_all()
    elif cmd == "sau-dung":
        print(json.dumps(sau_dung(Path(sys.argv[2])), ensure_ascii=False))


if __name__ == "__main__":
    main()
