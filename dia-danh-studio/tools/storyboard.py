"""Storyboard + quality gate BEFORE any build (anh's rule 16/12 01:26: no storyboard pass, no build).

For every beat it searches the real footage the build would use (no video download: Pixabay gives a
thumbnail per clip, local library clips give a frame), then scores the script against the quality standard
(bo-chuan-chat-luong.md). Output in data/storyboard/<slug>/:
  storyboard.jpg   one tile per beat: picture found + the line + on-screen text
  storyboard.json  per-beat footage, people flag, checks
  KET-QUA.md       PASS / FAIL with the reasons to fix
Exit code 0 = PASS (safe to queue), 1 = FAIL (rewrite, then run again).

  python tools/storyboard.py samples/niagara-winter.en.json [--queue]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from studio import footage  # noqa: E402
from studio import du_an  # noqa: E402
from studio.common import load_env, path_of  # noqa: E402

PEOPLE = ("people", "person", "man", "woman", "men", "women", "tourist", "crowd", "family", "couple", "girl", "boy",
          "child", "kid", "vendor", "market", "walking", "visitor", "festival", "parade", "hands", "friends", "street")
WPS = {"en": 2.47, "vi": 4.0}  # re-measured 16/12: Venice v2 1,115 words → 469 s on the EN timeline
MIN_SECONDS = du_an.STORYBOARD_MIN_S  # 15 s margin so the finished video is never under 8:00


def pixabay_thumb(cand: dict) -> str | None:
    vid = cand["id"].replace("pixabay-", "")
    try:
        import os
        import requests
        footage.shared_pace("pixabay-api", 0.8)
        r = requests.get("https://pixabay.com/api/videos/", params={"key": os.environ["PIXABAY_API_KEY"], "id": vid},
                         timeout=20)
        h = (r.json().get("hits") or [{}])[0]
        for size in ("small", "tiny", "medium"):
            t = (h.get("videos", {}).get(size) or {}).get("thumbnail")
            if t:
                return t
    except Exception:  # noqa: BLE001
        return None
    return None


def frame_of(path: str, out: Path) -> Path | None:
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", path, "-frames:v", "1", "-vf", "scale=480:-2",
                        str(out)], capture_output=True)
    return out if r.returncode == 0 and out.exists() else None


def fetch(url: str, out: Path) -> Path | None:
    import requests
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "DiaDanhStudio/1.0 (storyboard preview)"})
        if r.status_code == 200 and len(r.content) > 2000:
            out.write_bytes(r.content)
            return out
    except Exception:  # noqa: BLE001
        return None
    return None


def candidates_for(beat: dict, flt: dict) -> list[dict]:
    items = beat.get("cluster") or [beat]
    out = []
    for it in items:
        it = {"query": it.get("query") or beat.get("query", ""), "source": it.get("source") or beat.get("source", "any"),
              "match": it.get("match") or beat.get("match"), "exclude": it.get("exclude") or [], "alt": it.get("alt")}
        if not it["query"]:
            continue
        for c in footage.beat_candidates(it, flt):
            if not any(c["id"] == o["id"] for o in out):
                out.append(c)
    return out


def has_people(c: dict) -> bool:
    t = (c.get("text") or "").lower()
    return any(re.search(rf"\b{w}\b", t) for w in PEOPLE)


def real_voice_seconds(s: dict, lang: str) -> float | None:
    """Synthesize the narration with the channel's real voice (local TTS, cached: the build reuses every take),
    so the 8-minute rule is checked on the true length instead of a words-per-second guess."""
    try:
        import tempfile
        from studio import voice as voice_mod
        from studio.common import get_channel
        meta = s.get("meta", {})
        v = voice_mod.voice_for(get_channel(meta["channel"]), lang)
        total = 0.0
        tmp = Path(tempfile.mkdtemp(prefix="sb_voice_"))
        for g in s["segments"]:
            for bi, b in enumerate(g["beats"]):
                spoken = b.get("tts") or b["text"].strip()
                if lang == "vi" and not b.get("tts"):
                    from studio.vi_numbers import speak
                    spoken = speak(spoken)
                dur = voice_mod.synthesize_cached(spoken, tmp / "b.wav", v)
                total += dur / float(b.get("speed") or 1.0) + (0.25 if bi == len(g["beats"]) - 1 else 0.08)
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        return total
    except Exception as e:  # noqa: BLE001
        print("  (không đo được giọng thật, dùng ước tính theo số từ):", e)
        return None


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("--queue", action="store_true", help="on PASS, copy the script into the build queue")
    args = ap.parse_args()
    r = check(Path(args.script), args.queue)
    sys.exit(0 if r["status"] == "PASS" else 1)


def check(sp: Path, queue: bool = False) -> dict:
    class _A:
        pass
    args = _A()
    args.queue = queue
    s = json.loads(sp.read_text(encoding="utf-8"))
    meta = s.get("meta", {})
    lang = meta.get("market", "vi")
    slug = meta.get("slug") or sp.stem
    outdir = path_of("data") / "storyboard" / slug
    (outdir / "thumbs").mkdir(parents=True, exist_ok=True)
    flt = footage.tag_filter(meta.get("country", ""))

    beats = [(g["heading"], b) for g in s["segments"] for b in g["beats"]]
    rows, fails, warns = [], [], []
    for i, (heading, b) in enumerate(beats):
        cands = candidates_for(b, flt)
        vids = [c for c in cands if c.get("kind") == "video"]
        pick = (vids or cands or [None])[0]
        thumb = None
        if pick:
            tp = outdir / "thumbs" / f"{i:03d}.jpg"
            if tp.exists():
                thumb = tp
            elif pick["source"] == "pixabay":
                u = pixabay_thumb(pick)
                thumb = fetch(u, tp) if u else None
            elif pick["source"] in ("kho",) or pick.get("path"):
                thumb = frame_of(pick.get("path") or pick["url"], tp)
            elif pick.get("url"):
                thumb = fetch(pick["url"], tp)
        rows.append({"i": i, "heading": heading, "text": b["text"], "fx": [f.get("text") or f.get("num") or f.get("suffix")
                                                                        for f in b.get("fx", []) if f["type"] != "flash"],
                     "video": bool(vids), "people": bool(pick and has_people(pick)) or bool((b.get("cluster") or [{}])[0].get("people")),
                     "n_candidates": len(cands),
                     "pick": pick and {"id": pick["id"], "title": pick.get("title", "")[:80], "credit": pick.get("credit", ""),
                                        "page": pick.get("page", ""), "source": pick["source"]},
                     "thumb": str(thumb) if thumb else ""})

    # ---- checks (quality standard)
    words = sum(len(r["text"].split()) for r in rows)
    est = words / WPS.get(lang, 2.5) + len(rows) * 0.12 + 6  # + end screen
    measured = real_voice_seconds(s, lang)  # voices differ per channel (Grand Canyon 2.72 w/s, Venice 2.36 w/s)
    if measured:
        est = measured + 6
    if not s.get("why_watch"):
        fails.append("Thiếu mục 'vì sao người xem phải xem' (why_watch).")
    first = beats[0][1]
    if not any(f["type"] in ("count", "title", "quote") and float(f.get("at", 0)) <= 0.1 for f in first.get("fx", [])):
        fails.append("Câu mở đầu chưa có chữ/số bật lên ngay giây đầu (móc 5 giây).")
    if est < MIN_SECONDS:
        fails.append(f"Lời dự kiến {est / 60:.1f} phút, chưa đủ 8 phút ({words} từ, cần khoảng {int(MIN_SECONDS * WPS.get(lang, 2.5))}).")
    no_pic = [r["i"] + 1 for r in rows if not r["n_candidates"]]
    if no_pic:
        fails.append(f"{len(no_pic)} câu không tìm được cảnh nào: câu {no_pic[:15]}.")
    no_vid = [r["i"] + 1 for r in rows if not r["video"]]
    vid_share = 1 - len(no_vid) / len(rows)
    if vid_share < 0.85:
        fails.append(f"Chỉ {vid_share:.0%} câu có video quay thật (chuẩn ≥ 85%, phần còn lại là ảnh tư liệu): thiếu ở câu {no_vid[:15]}.")
    people_share = sum(r["people"] for r in rows) / len(rows)
    if people_share < 0.6:
        fails.append(f"Cảnh có người thật {people_share:.0%} (chuẩn ≥ 60%).")
    long_text = [t for r in rows for t in r["fx"] if t and len(re.sub(r"[\[\]]", "", str(t)).split()) > 6]
    if long_text:
        warns.append(f"{len(long_text)} chữ trên màn dài hơn 6 từ: {long_text[:3]}")
    # place relevance (16/12: Óc Eo came out with skulls, euro coins and tablets): most beats must ask for footage
    # that names the place itself; generic topics (reefs, nature) set meta.generic_ok with a reason
    toks = {w.lower() for w in re.findall(r"[A-Za-zÀ-ỹ]{4,}", meta.get("landmark", "") + " " + meta.get("fallback", ""))}
    named = sum(any(any(t in (w or "").lower() for t in toks for w in (it.get("match") or []) + [it.get("query", "")])
                    for it in (b.get("cluster") or [b])) for _, b in beats)
    place_share = named / max(1, len(beats))
    if toks and place_share < 0.5 and not meta.get("generic_ok"):
        fails.append(f"Chỉ {place_share:.0%} câu tìm cảnh có tên địa danh ({', '.join(sorted(toks))}); chuẩn ≥ 50% để hình khớp lời.")
    if not s.get("facts"):
        fails.append("Không có bảng dữ kiện có nguồn.")
    else:
        facts_text = " ".join(f["claim"] for f in s["facts"]).replace(".", "").replace(",", "")
        nums = sorted({n for r in rows for n in re.findall(r"\d[\d.,]*", r["text"]) if len(n.replace(".", "").replace(",", "")) >= 2})
        unsourced = [n for n in nums if n.replace(".", "").replace(",", "") not in facts_text]
        if unsourced:
            warns.append(f"Con số chưa thấy trong bảng nguồn: {unsourced[:10]}")
    status = "PASS" if not fails else "FAIL"

    # ---- storyboard image: 4 tiles per row
    W, TH = 480, 270
    cols = 4
    rh = TH + 110
    n = len(rows)
    img = Image.new("RGB", (cols * W, ((n + cols - 1) // cols) * rh + 60), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(str(ROOT / "assets/fonts/BeVietnamPro-Bold.ttf"), 18)
        small = ImageFont.truetype(str(ROOT / "assets/fonts/BeVietnamPro-Bold.ttf"), 15)
    except Exception:  # noqa: BLE001
        font = small = ImageFont.load_default()
    d.text((12, 14), f"{s['title']}  ·  {status}  ·  {est / 60:.1f} phút  ·  video {vid_share:.0%}  ·  người {people_share:.0%}",
           fill="black", font=font)
    for r in rows:
        x, y = (r["i"] % cols) * W, 60 + (r["i"] // cols) * rh
        if r["thumb"]:
            try:
                t = Image.open(r["thumb"]).convert("RGB")
                t.thumbnail((W - 8, TH))
                img.paste(t, (x + 4, y))
            except Exception:  # noqa: BLE001
                pass
        else:
            d.rectangle([x + 4, y, x + W - 4, y + TH], fill="#f3d6d6")
            d.text((x + 20, y + TH // 2), "KHÔNG CÓ CẢNH", fill="#b00020", font=font)
        tag = ("VIDEO" if r["video"] else "ẢNH") + (" · NGƯỜI" if r["people"] else "")
        d.rectangle([x + 4, y, x + 150, y + 24], fill="#000000")
        d.text((x + 10, y + 3), f"{r['i'] + 1}. {tag}", fill="#FFC83D", font=small)
        txt = r["text"]
        lines, cur = [], ""
        for w in txt.split():
            if len(cur) + len(w) > 52:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        for k, ln in enumerate(lines[:4]):
            d.text((x + 6, y + TH + 4 + k * 20), ln, fill="black", font=small)
        if r["fx"]:
            d.text((x + 6, y + TH + 86), ("▶ " + " | ".join(str(f) for f in r["fx"] if f))[:60], fill="#1d6fa3", font=small)
    img.save(outdir / "storyboard.jpg", quality=82)
    (outdir / "storyboard.json").write_text(json.dumps({"status": status, "fails": fails, "warns": warns, "minutes": round(est / 60, 1),
                                                        "video_share": vid_share, "people_share": people_share, "beats": rows},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Storyboard: {s['title']}", "", f"**Kết quả: {status}**  ·  lời dự kiến {est / 60:.1f} phút  ·  "
          f"câu có video thật {vid_share:.0%}  ·  cảnh có người {people_share:.0%}", "",
          f"Vì sao phải xem: {s.get('why_watch', '(thiếu)')}", ""]
    if fails:
        md += ["## Phải sửa trước khi dựng"] + [f"- {x}" for x in fails] + [""]
    if warns:
        md += ["## Nên xem"] + [f"- {x}" for x in warns] + [""]
    (outdir / "KET-QUA.md").write_text("\n".join(md), encoding="utf-8")
    print(f"{status} · {est / 60:.1f} phút · video {vid_share:.0%} · người {people_share:.0%} · {outdir}")
    for x in fails:
        print("  FAIL:", x)
    for x in warns:
        print("  WARN:", x)
    if status == "PASS" and args.queue:
        from studio.hang_cho import da_dung
        if da_dung(sp):  # anh 17/12: an episode already built never re-enters the build queue
            print("  → KHÔNG đưa vào hàng chờ:", da_dung(sp))
            args.queue = False
    if status == "PASS" and args.queue:
        q = path_of("data") / "kich-ban-cho"
        q.mkdir(parents=True, exist_ok=True)
        (q / f"{slug}.json").write_text(sp.read_text(encoding="utf-8"), encoding="utf-8")
        print("  → đã đưa vào hàng chờ dựng")
    return {"status": status, "fails": fails, "warns": warns, "minutes": round(est / 60, 1), "video_share": vid_share,
            "people_share": people_share, "dir": str(outdir)}


if __name__ == "__main__":
    main()
