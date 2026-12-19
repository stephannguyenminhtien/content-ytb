"""Shared helpers for scripts Claude writes by hand (option B: Gemini free tier out of quota / too short).

A topic file (tools/soan_<id>.py) only declares data: TOPIC, FACTS, SHOTS, SEG, WHY, the titles and the two Shorts.
This module turns it into the builder's EN + VI script files, runs the storyboard gate, and drops a passing
script into data/kich-ban-nap (the intake hands it to the fetcher reviews it, downloads the cluster shots, then the builder builds).

  .venv/bin/python tools/soan_<id>.py            # write samples/<id>.{en,vi}.json + run the gate
  .venv/bin/python tools/soan_<id>.py --tha      # same, and drop into kich-ban-nap on PASS
  .venv/bin/python tools/soan_chung.py probe "Edinburgh" "edinburgh castle" "edinburgh royal mile" ...

Rules carried from anh (17/12): every beat has its on-screen fx and sfx on chapter starts; chapters are clusters of
4–8 beats that reuse the same 2–3 shots (wide → medium → close of one subject at one place); every shot query starts
with the place name and `match` holds the place name; ≥ 60% of beats show real people; ≥ 8:15 of real voice.
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CHANNELS = {  # plan channel → build channel (music/voice) and channel display name
    "before-you-visit": ("di-dung-cach", "Before You Visit"),
    "worth-it": ("kinh-te-dia-danh", "Worth It?"),
    "skip-this": ("di-dung-cach", "Skip This, See That"),
    "before-its-gone": ("thanh-pho-mat", "Before It's Gone"),
    "then-now": ("thanh-pho-mat", "Then & Now"),
    "how-built": ("cong-trinh", "How It Was Built"),
    "how-nature": ("trai-dat", "How Nature Built It"),
    "hidden-sea": ("bi-an", "Hidden Southeast Asia"),
    "tourists-miss": ("nguoi-ban-dia", "What Tourists Miss"),
}


def P(q, match, people=False):
    """One shot: Pixabay query (place name first), words that must be in the clip tags, real people in it."""
    return {"query": q, "source": "pixabay", "match": match, "people": people}


def T(text, at=0.0, size="m"):
    return {"type": "title", "text": text, "at": at, "size": size}


def C(to, suf, at=0.3, pre=""):
    return {"type": "count", "to": to, "suffix": suf, "at": at, "prefix": pre}


def K(text, at=0.1):
    return {"type": "kicker", "text": text, "at": at}


def CH(num, text):
    return {"type": "chapter", "num": num, "text": text, "at": 0.0}


def X(text, at=0.2):
    return {"type": "strike", "text": text, "at": at}


def L(text, at=0.3):
    return {"type": "label", "text": text, "at": at}


def B(en, vi, fx_en=None, fx_vi=None, shot="medium", **kw):
    """One beat. Pictures come from the chapter's cluster unless `pics` is given."""
    return {"en": en, "vi": vi, "fx_en": fx_en or [], "fx_vi": fx_vi, "shot": shot, **kw}


def chapter(heading, cluster, beats):
    """A chapter = one cluster: its beats rotate through the same 2–3 shots (wide → medium → close)."""
    return (heading, cluster, beats)


def _beat_cluster(cluster, i, b):
    if b.get("pics"):
        return [dict(p) for p in b["pics"]]
    n = len(cluster)
    # Each beat leads with the next shot of the cluster, so the preview tile (first hit of the lead query) varies.
    order = [cluster[(i + k) % n] for k in range(n)]
    if b.get("q"):  # a beat-specific shot that matches its own line goes first
        lead = b["q"] if isinstance(b["q"], list) else [b["q"]]
        order = lead + [c for c in order if c not in lead]
    return [dict(p) for p in order]


def build_script(mod, lang):
    t = mod.TOPIC
    segs = []
    for heading, cluster, beats in mod.SEG:
        out = []
        for i, b in enumerate(beats):
            cl = _beat_cluster(cluster, i, b)
            fx = b["fx_en"] if lang == "en" else (b["fx_vi"] if b["fx_vi"] is not None else b["fx_en"])
            nb = {"text": b[lang], "shot_type": b.get("shot", "medium"), "query": cl[0]["query"], "source": "pixabay",
                  "match": cl[0]["match"], "cluster": cl, "overlay": "", "fx": fx}
            if any(f.get("type") == "chapter" for f in fx):
                nb["sfx"] = "boom"
            for k in ("sfx", "min_shots", "speed", "music_in"):
                if k in b:
                    nb[k] = b[k]
            out.append(nb)
        segs.append({"heading": heading, "beats": out})
    allb = [b for g in segs for b in g["beats"]]
    allb[0].update({"sfx": "boom", "min_shots": 3, "speed": 1.05})
    allb[1].setdefault("sfx", "whoosh")
    allb[1]["speed"] = 1.05
    allb[1]["fx"] = [{"type": "flash", "at": 0}] + [f for f in allb[1]["fx"] if f.get("type") != "flash"]
    allb[2].update({"music_in": True, "speed": 1.05})

    def pick(prefixes):
        return [[si, bi] for p in prefixes for si, g in enumerate(segs) for bi, bb in enumerate(g["beats"])
                if bb["text"].startswith(p)][:6]
    sh = mod.SHORTS[lang]
    shorts = []
    for k, s in enumerate(sh):
        p = pick(s["pick"])
        if not p:
            raise SystemExit(f"Short {k} [{lang}]: no beat starts with {s['pick']}")
        item = {"title": s["title"], "pick": p}
        if k == 0:
            item["hook_text"] = s["fx"]
        else:
            item["hook"] = {"text": s["hook"], "like": p[0], "fx": [T(s["fx"], 0.02, "l")]}
        shorts.append(item)
    build_ch = CHANNELS[t["channel"]][0]
    day = time.strftime("%Y-%m-%d")
    meta = {"channel": build_ch, "market": lang, "landmark": t["place"], "country": t.get("country", ""),
            "fallback": t.get("fallback", t["place"].lower()), "slug": f"{t['id']}-{lang}", "plan_channel": t["channel"],
            "topic_id": t["id"], "writer": "claude"}
    if t.get("generic_ok"):
        meta["generic_ok"] = t["generic_ok"]
    hd = mod.HEAD[lang]
    return {"title": hd["title"], "title_alternatives": hd.get("alts", []), "thumbnail_text": hd["thumb"],
            "description_intro": hd["intro"], "tags": mod.TAGS, "main_entity": t["place"],
            "related_entities": t.get("related", []), "segments": segs,
            "facts": [{"claim": c, "status": "confirmed", "source_url": u, "source_name": n} for c, (u, n) in mod.FACTS],
            "style": "v2", "open_questions": [], "why_watch": mod.WHY, "shorts": shorts, "meta": meta,
            "_out": f"KENH/{t['channel']}/{day}_{t['id']}"}


def stats(s):
    beats = [b for g in s["segments"] for b in g["beats"]]
    return len(beats), sum(len(b["text"].split()) for b in beats)


def main(mod):
    tha = "--tha" in sys.argv
    paths = {}
    for lang in ("en", "vi"):
        s = build_script(mod, lang)
        out = s.pop("_out")
        if lang == "en":
            s["meta"]["out"] = out
        p = ROOT / "samples" / f"{mod.TOPIC['id']}.{lang}.json"
        paths[lang] = p
        p.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        n, w = stats(s)
        print(p.name, n, "beats", w, "words")
    en = json.loads(paths["en"].read_text(encoding="utf-8"))
    en["meta"]["vi_script"] = str(paths["vi"])
    paths["en"].write_text(json.dumps(en, ensure_ascii=False, indent=1), encoding="utf-8")
    if "--khong-ra-soat" in sys.argv:
        return 0
    rc = subprocess.call([sys.executable, str(ROOT / "tools" / "storyboard.py"), str(paths["en"])], cwd=ROOT)
    if rc == 0 and tha:
        q = ROOT / "data" / "kich-ban-nap"  # anh 17/12: every finished script goes to ONE intake folder first
        q.mkdir(parents=True, exist_ok=True)
        dst = q / f"{time.strftime('%Y%m%d%H%M')}_{mod.TOPIC['id']}.json"
        shutil.copy(paths["en"], dst)
        (q / f"{mod.TOPIC['id']}.DANG-VIET").unlink(missing_ok=True)  # claim marker shared with the other writer machines
        print("THẢ VÀO CHỖ NHẬN:", dst)
        set_status(mod.TOPIC["id"], "da-viet")
    return rc


def set_status(topic_id, st):
    """Tiny read-modify-write on data/de-tai.json (the auto writer only takes topics marked 'cho')."""
    # Ledger outside data/ so statuses survive a temp-storage swap and can be replayed onto the NAS copy.
    with open(Path.home() / "DIA_DANH_STUDIO" / "claude-trang-thai-de-tai.log", "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{topic_id}\t{st}\n")
    p = ROOT / "data" / "de-tai.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    if not any(x["id"] == topic_id for x in d):  # topic Claude proposed itself: register it so the list stays complete
        t = getattr(sys.modules.get("__main__"), "TOPIC", {}) or {}
        d.append({"id": topic_id, "channel": t.get("channel", ""), "place": t.get("place", ""), "nguon": "claude"})
    for x in d:
        if x["id"] == topic_id:
            x["trang_thai"] = st
            x["xong_luc"] = time.strftime("%Y-%m-%d %H:%M")
            x["viet_boi"] = "claude"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def probe(place, queries, country=""):
    """How many real videos Pixabay has for each query (place word must be in the tags)."""
    from studio import footage
    from studio.common import load_env
    load_env()
    flt = footage.tag_filter(country)
    word = place.lower().split()[0]
    for q in queries:
        cands = footage.beat_candidates({"query": q, "source": "pixabay", "match": [word]}, flt)
        vids = [c for c in cands if c.get("kind") == "video"]
        ppl = sum(any(w in (c.get("text") or "").lower() for w in ("people", "tourist", "crowd", "man", "woman", "walking",
                                                                   "street", "market", "person", "girl", "couple"))
                  for c in vids)
        tags = "; ".join((c.get("text") or "")[:50] for c in vids[:3])
        print(f"{len(vids):3d} vid {ppl:3d} ppl  {q:40s} {tags}")


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "probe":
    probe(sys.argv[2], sys.argv[3:])
