"""Dây chuyền tự động (chủ kênh 16/12): đề tài → nghiên cứu → kịch bản (EN gốc + VI viết lại) → kiểm nguồn →
storyboard + cổng kiểm (chưa đạt thì tự viết lại, tối đa 3 vòng) → dựng hình 1 lần theo bản EN → bản âm thanh VI
khớp cùng hình → Shorts → kiểm trước khi xuất → NAS → dọn tệp tạm → đề tài kế.

Chỉ sản xuất, KHÔNG đăng YouTube.

  python tools/day_chuyen.py                 # chạy liên tục theo data/de-tai.json
  python tools/day_chuyen.py --mot <id>      # chỉ một đề tài
  python tools/day_chuyen.py --khong-dung    # chỉ tới storyboard (kiểm thử)
Nhật ký: NAS 07_NHAT_KY/day-chuyen.log · trạng thái: data/day-chuyen-trang-thai.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

__import__("os").environ.setdefault("AI_LOCAL", "1")  # anh 17/12: đội viết chạy bằng mô hình local; AI_LOCAL=0 để quay lại Gemini
# anh 17/12 23:42: đội viết lưu tạm trên Mac (thư mục trong du-an.doi-viet-local.yaml), mai chuyển NAS. Muốn ghi thẳng NAS
# lại: đặt CONTENT_YTB_DU_AN=config/du-an.yaml và STUDIO_DATA_DIR rỗng ("") trước khi chạy.
__import__("os").environ.setdefault("CONTENT_YTB_DU_AN", str(ROOT / "config" / "du-an.doi-viet-local.yaml"))
from studio import ai_gemini, doi_kich_ban, du_an  # noqa: E402
__import__("os").environ.setdefault("STUDIO_DATA_DIR", str(du_an.NAS / "06_DU_LIEU"))
from studio.common import load_env, path_of  # noqa: E402

from studio.goc import goc as _goc  # noqa: E402
NAS_LOG = _goc() / "07_NHAT_KY" / "day-chuyen.log"
QUALITY = (ROOT.parent / "van-hanh-youtube" / "bo-chuan-chat-luong.md")

GIU_TOI_DA = 10  # writer keeps writing until this many scripts wait (anh 16/12: đội viết không nghỉ)
CHANNELS = {  # plan channel → (build channel id for music/voice, style notes)
    "before-you-visit": ("di-dung-cach", "Before You Visit: practical '10 things to know' list, bright, real tourists, numbered items, fast 2–3 s cuts, upbeat"),
    "worth-it": ("kinh-te-dia-danh", "Worth It?: review with a 5-item score shown on screen, final verdict at the end, neutral music"),
    "skip-this": ("di-dung-cach", "Skip This, See That: A vs B comparison, crowds and prices compared, light suspense"),
    "before-its-gone": ("thanh-pho-mat", "Before It's Gone: cold tone, present-day footage vs data, countdown, low music"),
    "then-now": ("thanh-pho-mat", "Then & Now: how the place changed over 100 years, old-newspaper style text, piano"),
    "how-built": ("cong-trinh", "How It Was Built: engineering explained with real numbers, arrows and measurements, light electronic"),
    "how-nature": ("trai-dat", "How Nature Built It: wide landscapes, rock layers, million-year timeline, cinematic"),
    "hidden-sea": ("bi-an", "Hidden Southeast Asia: storytelling countdown of 5 clues, old paintings and maps, Asian music"),
    "tourists-miss": ("nguoi-ban-dia", "What Tourists Miss: zoom in on hidden details on real footage, playful"),
}


def log(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    try:
        with NAS_LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def status(update: dict) -> None:
    f = path_of("data") / "day-chuyen-trang-thai.json"
    cur = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    cur.update(update)
    cur["cap_nhat"] = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
    f.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")


# ----------------------------------------------------------------------------- AI steps

RESEARCH_SYS = """You are a meticulous fact researcher for documentary and travel YouTube videos.
Use Google Search. Collect only facts you can attribute to a specific, reliable page (official sites, park services,
UNESCO, government, museums, major news, peer-reviewed or encyclopedic sources). For each fact give the exact
source URL. Mark anything uncertain as such. Prefer facts that are surprising, specific (numbers with units,
dates, names) and useful to a viewer. Output plain text: one fact per line as  FACT | SOURCE_URL | SOURCE_NAME."""

SCRIPT_SYS = """You write YouTube scripts for an English-speaking (US) audience, with a parallel Vietnamese version
for Vietnamese viewers of the SAME video (YouTube multi-language audio: one picture, two voice tracks).

Hard rules (a quality gate will reject the script otherwise):
- Answer first, in why_watch: why would this viewer watch this video instead of the others? One sentence.
- Beat 1 is the hook: a specific surprising fact or open question in the first 5 seconds. No greetings,
  no channel intro. The title's promise must be delivered or clearly set up before 0:30.
- Length: 1,250–1,400 English words in total (COUNT THEM: under 1,200 words is rejected), 65–80 beats,
  each beat 1–2 short sentences (12–25 words). Sentences ≤ 20 words, plain US 8th-grade English.
- Every 60–90 seconds a re-hook (question or promise of what comes next). End with a specific next-episode
  promise, never "thanks for watching".
- Facts: ONLY use facts from the research notes. Every number, date and name you state must appear in a fact in
  the `facts` list, and every fact's source_url must be one of the research source URLs. If unsure, leave it out.
- US units first (feet, miles, °F, USD) with metric in parentheses when useful.
- Vietnamese (`vi`): rewritten naturally for Vietnamese viewers (not a literal translation), metric units, and it must
  take about the same time to read aloud as the English beat: Vietnamese text is usually 1.6–1.8× the English word
  count for the same duration.
- On-screen text (`fx`): at most 6 words each, digits not words, [square brackets] around 1–2 highlight words.
  Types: chapter {num,text} at the first beat of each chapter; count {to,suffix} for key numbers; title {text,size m|l};
  kicker {text} for place/date labels; strike {text} for a myth being crossed out; label {text} for warnings or
  "HYPOTHESIS". `at` = 0..1 position in the beat. Beat 1: a count or title at 0.0.
  FULL EDIT PLAN (anh 17/12): the script is the edit. Every beat carries its on-screen text effect (fx) so the editor
  decides nothing: numbers → count, places/dates → kicker, myths → strike, key phrase → title. Mark transitions with
  `sfx`: "boom" on every chapter's first beat, "whoosh" on reveals. Write in CLUSTERS: each chapter is one cluster of
  4–8 beats on one sub-subject at one location, and all its beats reuse the same 2–3 shot queries (wide → medium →
  close of the same subject), so the footage is fetched and cut cluster by cluster.
- Footage (`shots`): 2–3 shots per beat showing exactly what the beat names, as a cluster of the same subject
  (wide → medium → close). Each shot: a 2–4 word English Pixabay video search, `match` = 1–3 words that must be in the
  clip tags (the subject), `people` = true if the shot shows real people. At least 60% of beats must show real people
  (tourists, locals, workers, families). Real video only, never illustrations or AI images.
  DETAILED STORYBOARD (anh 17/12): every shot query MUST start with the place name and then the concrete visible
  subject of that line, e.g. "Prague Charles Bridge tourists", "Prague old town square crowd", never a bare generic
  word like "coins", "skull", "office" or "phone". `match` MUST include the place name (e.g. ["prague"]). If a line
  is about something that cannot be filmed at the place (a date, a law, a person from history), show the place where
  it happened or where people experience it today, not stock objects.
- Shorts: 2 Shorts of 20–40 s. Each has its own hook line (hook_en, hook_vi) that grabs in the first second, then
  4–6 beats picked by index from the script.
"""

FX = {"type": "object", "properties": {
    "type": {"type": "string", "enum": ["chapter", "count", "title", "kicker", "strike", "label", "quote"]},
    "at": {"type": "number"}, "num": {"type": "string"}, "text": {"type": "string"}, "to": {"type": "number"},
    "suffix": {"type": "string"}, "size": {"type": "string", "enum": ["s", "m", "l", "xl"]}, "by": {"type": "string"}},
    "required": ["type", "at"]}
SHOT = {"type": "object", "properties": {"query": {"type": "string"}, "match": {"type": "array", "items": {"type": "string"}},
                                          "people": {"type": "boolean"}}, "required": ["query", "match", "people"]}
BEAT = {"type": "object", "properties": {
    "en": {"type": "string"}, "vi": {"type": "string"},
    "shot_type": {"type": "string", "enum": ["aerial", "wide", "medium", "close", "detail", "beauty"]},
    "shots": {"type": "array", "items": SHOT}, "fx_en": {"type": "array", "items": FX}, "fx_vi": {"type": "array", "items": FX}},
    "required": ["en", "vi", "shot_type", "shots", "fx_en", "fx_vi"]}
SCHEMA = {"type": "object", "properties": {
    "title_en": {"type": "string"}, "title_vi": {"type": "string"},
    "title_alternatives_en": {"type": "array", "items": {"type": "string"}},
    "thumbnail_text_en": {"type": "string"}, "thumbnail_text_vi": {"type": "string"},
    "why_watch": {"type": "string"}, "description_en": {"type": "string"}, "description_vi": {"type": "string"},
    "tags": {"type": "array", "items": {"type": "string"}},
    "facts": {"type": "array", "items": {"type": "object", "properties": {
        "claim": {"type": "string"}, "source_url": {"type": "string"}, "source_name": {"type": "string"}},
        "required": ["claim", "source_url", "source_name"]}},
    "segments": {"type": "array", "items": {"type": "object", "properties": {
        "heading": {"type": "string"}, "beats": {"type": "array", "items": BEAT}}, "required": ["heading", "beats"]}},
    "shorts": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"}, "hook_en": {"type": "string"}, "hook_vi": {"type": "string"},
        "hook_fx_en": {"type": "string"}, "beat_indexes": {"type": "array", "items": {"type": "integer"}}},
        "required": ["title", "hook_en", "hook_vi", "hook_fx_en", "beat_indexes"]}}},
    "required": ["title_en", "title_vi", "thumbnail_text_en", "why_watch", "facts", "segments", "shorts"]}


def wiki_research(topic: dict) -> tuple[str, list[dict]]:
    """Fallback when Google Search grounding has no quota: the topic's Wikipedia articles (free API, no key).
    Facts must then cite these article URLs; current-season details (prices, dates) are NOT covered."""
    import requests
    ua = {"User-Agent": "DiaDanhStudio/1.0 (research for licensed documentary scripts; low volume)"}
    api = "https://en.wikipedia.org/w/api.php"
    q = f"{topic['place']} {topic.get('wiki_hint', '')}".strip()
    r = requests.get(api, params={"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"},
                     headers=ua, timeout=30)
    titles = [h["title"] for h in r.json().get("query", {}).get("search", [])][:2]
    notes, sources = [], []
    for t in titles:
        time.sleep(1)
        r = requests.get(api, params={"action": "query", "prop": "extracts", "explaintext": 1, "titles": t, "format": "json",
                                      "redirects": 1}, headers=ua, timeout=30)
        for pg in r.json().get("query", {}).get("pages", {}).values():
            text = (pg.get("extract") or "")[:22000]
            if not text:
                continue
            url = "https://en.wikipedia.org/wiki/" + pg["title"].replace(" ", "_")
            notes.append(f"SOURCE: {url}\n{text}")
            sources.append({"url": url, "title": f"Wikipedia: {pg['title']}"})
    # 17/12: Wikipedia-only research made every episode CAN-SUA. Add free non-Wikipedia sources:
    # the place's official website (Wikidata P856) and its Wikivoyage travel guide (practical, current-ish details).
    for t in titles[:1]:
        for extra in _official_and_guide(t, ua):
            notes.append(f"SOURCE: {extra['url']}\n{extra['text']}")
            sources.append({"url": extra["url"], "title": extra["title"]})
    if not sources:
        raise RuntimeError("Gemini: không có nguồn nghiên cứu (Wikipedia trả rỗng)")
    note = ("NOTE: research comes only from the sources below. Prefer the official site and the travel guide for practical "
            "facts and cite them; do not state current prices, opening hours or this season's dates unless they are in the "
            "text below.\n\n")
    return note + "\n\n".join(notes), sources


def _page_text(url: str, ua: dict, limit: int = 15000) -> str:
    import re as _re
    import requests
    r = requests.get(url, headers=ua, timeout=30)
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return ""
    h = _re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", r.text)
    h = _re.sub(r"(?s)<[^>]+>", " ", h)
    return _re.sub(r"\s+", " ", h).strip()[:limit]


def _official_and_guide(wiki_title: str, ua: dict) -> list[dict]:
    """Official website of the place (Wikidata P856) and its Wikivoyage guide. Free, no key; failures are skipped."""
    import requests
    out = []
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "prop": "pageprops",
                         "titles": wiki_title, "redirects": 1, "format": "json"}, headers=ua, timeout=30)
        qid = next(iter(r.json()["query"]["pages"].values())).get("pageprops", {}).get("wikibase_item")
        if qid:
            e = requests.get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", headers=ua, timeout=30).json()
            for c in e["entities"][qid].get("claims", {}).get("P856", [])[:1]:
                url = c["mainsnak"]["datavalue"]["value"]
                text = _page_text(url, ua)
                if len(text) > 500:
                    out.append({"url": url, "title": f"Official site: {wiki_title}", "text": text})
    except Exception:  # noqa: BLE001
        pass
    try:
        r = requests.get("https://en.wikivoyage.org/w/api.php", params={"action": "query", "prop": "extracts",
                         "explaintext": 1, "titles": wiki_title, "redirects": 1, "format": "json"}, headers=ua, timeout=30)
        for pg in r.json().get("query", {}).get("pages", {}).values():
            text = (pg.get("extract") or "")[:20000]
            if len(text) > 500:
                out.append({"url": "https://en.wikivoyage.org/wiki/" + pg["title"].replace(" ", "_"),
                            "title": f"Wikivoyage: {pg['title']}", "text": text})
    except Exception:  # noqa: BLE001
        pass
    return out


def research(topic: dict) -> tuple[str, list[dict]]:
    user = (f"Topic: {topic['place']} — angle: {topic['angle']}.\nChannel: {topic['channel_style']}\n"
            f"Find 25–40 verified, specific facts a viewer would not already know, useful for an 8-minute video. "
            f"Include current-season practical details when relevant (dates, prices, rules) for {dt.date.today():%B %Y}.")
    try:
        return ai_gemini.research_with_web("pro", RESEARCH_SYS, user, 12)
    except RuntimeError as e:
        log(f"[{topic['id']}] Google Search của Gemini chưa dùng được ({str(e)[:80]}); dùng Wikipedia làm nguồn")
        return wiki_research(topic)


def write_script(topic: dict, notes: str, sources: list[dict], feedback: str = "", draft: dict | None = None) -> dict:
    src = "\n".join(f"- {s['url']}  ({s.get('title', '')})" for s in sources[:60])
    if ai_gemini.local_only():  # local model: smaller context; keep the start of EVERY source block (official site,
        parts = notes.split("\n\nSOURCE: ")  # Wikivoyage too, or the 1/3 non-Wikipedia facts rule can never pass)
        per = max(2000, 24000 // max(1, len(parts)))
        notes = "\n\nSOURCE: ".join(x[:per] for x in parts)
    user = (f"Channel style: {topic['channel_style']}\nTopic: {topic['place']} — {topic['angle']}\n\n"
            f"RESEARCH NOTES:\n{notes}\n\nALLOWED SOURCE URLS:\n{src}\n")
    try:  # 19/12: bài học tự rút từ các video trước (tri-tue/ → NAS 00_TRI_NAO/Tu-duy); lỗi gì cũng viết như cũ
        from studio import tri_tue
        bai_hoc, tep_bai_hoc = tri_tue.khoi_nhan(topic.get("channel", ""))
        if bai_hoc:
            user += bai_hoc
            if not draft:
                log(f"[{topic['id']}] thêm bài học tự học từ {tep_bai_hoc} ({len(bai_hoc)} ký tự)")
    except Exception as e:  # noqa: BLE001
        log(f"[{topic['id']}] bỏ qua bài học tự học: {str(e)[:80]}")
    try:  # 19/12 anh: nguyên tắc kịch bản hay hơn + không lặp cách làm của các tập trước cùng kênh
        from studio import nang_cap_kich_ban as nc
        user += nc.nguyen_tac() + nc.cach_lam_cu(topic.get("channel", ""))
    except Exception as e:  # noqa: BLE001
        log(f"[{topic['id']}] bỏ qua nguyên tắc/cách làm cũ: {str(e)[:80]}")
    if feedback and draft:
        user += (f"\n\nYour previous draft FAILED the quality gate. Fix every point, keep what was good:\n{feedback}\n\n"
                 f"PREVIOUS DRAFT JSON:\n{json.dumps(draft, ensure_ascii=False)[:60000]}")
    quality = QUALITY.read_text(encoding="utf-8")[:6000] if QUALITY.exists() else ""
    return ai_gemini.ask_json("pro", SCRIPT_SYS + "\n\nQUALITY STANDARD (excerpt):\n" + quality, user, SCHEMA, 60000)


def expand_short(d: dict, topic: dict, notes: str, target_words: int = 1320) -> dict:
    """Free Gemini 'lite' models write ~300 words when asked for 1,300 in one go (17/12: 9 of 9 drafts failed on length).
    Grow the draft segment by segment instead: each call only adds 4–6 beats to one chapter, a size lite models do."""
    def words(x):
        return sum(len(b.get("en", "").split()) for g in x.get("segments", []) for b in g.get("beats", []))
    segs = d.get("segments") or []
    if not segs:
        return d
    extra_schema = {"type": "object", "properties": {"beats": {"type": "array", "items": BEAT}}, "required": ["beats"]}
    for _ in range(5):  # at most 5 passes over the chapters
        if words(d) >= target_words:
            break
        need = target_words - words(d)
        per = max(60, need // len(segs) + 20)
        for g in segs:
            if words(d) >= target_words:
                break
            have = "\n".join(b.get("en", "") for b in g["beats"])
            user = (f"Topic: {topic['place']} — {topic['angle']}\nChapter: {g.get('heading', '')}\n"
                    f"Lines already in this chapter:\n{have}\n\nRESEARCH NOTES:\n{notes[:12000]}\n\n"
                    f"Write 4–6 NEW beats (about {per} English words in total) that continue this chapter with new, "
                    f"specific facts from the research notes only (no repeats, no invented numbers). Same rules as the "
                    f"script: en + vi, shots whose query starts with '{topic['place']}', fx for numbers and places. "
                    f"Stay on the video's question: {topic['angle']} No general city history that does not answer it.")
            try:
                more = ai_gemini.ask_json("flash", SCRIPT_SYS, user, extra_schema, 12000).get("beats") or []
            except Exception as e:  # noqa: BLE001
                log(f"[{topic['id']}] mở rộng chương lỗi: {str(e)[:80]}")
                continue
            have_set = {_norm(b.get("en", "")) for gg in segs for b in gg["beats"]}
            g["beats"].extend(b for b in more if b.get("en") and b.get("vi") and _norm(b["en"]) not in have_set)
    log(f"[{topic['id']}] mở rộng kịch bản lên {words(d)} từ")
    return d


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def dedupe(d: dict) -> dict:
    """Local models repeat whole lines (17/12 Los Angeles: beats 1–2 again as 4–5). Keep the first copy only."""
    seen, dup = set(), []
    for i, b in enumerate((b for g in d.get("segments", []) for b in g.get("beats", [])), 1):
        k = _norm(b.get("en", ""))
        if not k or k in seen:
            dup.append(i)
        seen.add(k)
    return drop_unfilmable(d, dup) if dup else d  # same removal keeps the Shorts indexes aligned


def drop_unfilmable(d: dict, nos: list[int]) -> dict:
    """Remove the few lines the footage library has no clip for (1-based over all beats), keeping Shorts indexes aligned.
    17/12: Rome failed 3 rounds on a single such line while 11 minutes long."""
    drop = {n - 1 for n in nos}
    k, remap = 0, {}
    for g in d.get("segments", []):
        kept = []
        for b in g.get("beats", []):
            if k not in drop:
                kept.append((k, b))
            k += 1
        g["_kept"] = kept
    new_i = 0
    for g in d.get("segments", []):
        for old, _ in g["_kept"]:
            remap[old] = new_i
            new_i += 1
        g["beats"] = [b for _, b in g.pop("_kept")]
    d["segments"] = [g for g in d["segments"] if g["beats"]]
    for sh in d.get("shorts", []):
        sh["beat_indexes"] = [remap[i] for i in sh.get("beat_indexes", []) if i in remap]
    return d


def fact_gate(d: dict, sources: list[dict], notes: str = "") -> list[str]:
    """Drop facts whose URL is not from research; report numbers in the text that no fact supports."""
    allowed = {s["url"].split("#")[0].rstrip("/") for s in sources}
    kept, problems = [], []
    for f in d.get("facts", []):
        u = f.get("source_url", "").split("#")[0].rstrip("/")
        if u in allowed or any(u.startswith(a) or a.startswith(u) for a in allowed):
            kept.append(f)
        else:
            problems.append(f"Fact without a research URL removed: {f.get('claim', '')[:80]}")
    d["facts"] = kept
    facts_text = " ".join(f["claim"] for f in kept).replace(",", "").replace(".", "")
    for g in d.get("segments", []):
        for b in g["beats"]:
            for n in re.findall(r"\d[\d,.]*", b["en"]):
                core = n.replace(",", "").replace(".", "")
                if len(core) >= 2 and core not in facts_text:
                    if notes and core in notes.replace(",", "").replace(".", ""):
                        continue  # stated in the research text itself (cited source), accept
                    problems.append(f"Number {n} in “{b['en'][:60]}” is not in any sourced fact")
    return problems


def to_scripts(d: dict, topic: dict) -> dict[str, dict]:
    """Model JSON → the builder's per-language script files (same beats, same pictures)."""
    out = {}
    flat = []
    for lang in ("en", "vi"):
        segs = []
        for g in d["segments"]:
            beats = []
            for b in g["beats"]:
                cl = [{"query": s["query"], "source": "pixabay", "match": [m.lower() for m in s["match"]] or [s["query"].split()[0]],
                       "people": bool(s.get("people"))} for s in b["shots"][:3]] or [{"query": topic["place"], "source": "pixabay",
                                                                                     "match": [topic["place"].split()[0].lower()]}]
                fx = b.get("fx_en" if lang == "en" else "fx_vi") or (b.get("fx_en") if lang == "vi" else [])
                beats.append({"text": b[lang], "shot_type": b.get("shot_type", "wide"), "query": cl[0]["query"],
                              "source": "pixabay", "match": cl[0]["match"], "cluster": cl, "overlay": "", "fx": fx})
            segs.append({"heading": g["heading"], "beats": beats})
        # hook beat feel: SFX on chapter cards, boom at the hook, music after beat 3
        allb = [b for g in segs for b in g["beats"]]
        if allb:
            allb[0].update({"sfx": "boom", "min_shots": 3, "speed": 1.05})
            if len(allb) > 1:
                allb[1]["fx"] = [{"type": "flash", "at": 0}] + allb[1]["fx"]
                allb[1].update({"sfx": "whoosh", "speed": 1.05})
            if len(allb) > 2:
                allb[2].update({"music_in": True, "speed": 1.05})
        for b in allb:
            if any(f.get("type") == "chapter" for f in b["fx"]):
                b["sfx"] = "boom"
        index = [[si, bi] for si, g in enumerate(segs) for bi, _ in enumerate(g["beats"])]
        shorts = []
        for sh in d.get("shorts", [])[:2]:
            pick = [index[i] for i in sh.get("beat_indexes", []) if 0 <= i < len(index)][:6]
            if not pick:
                continue
            hook = sh["hook_en"] if lang == "en" else sh["hook_vi"]
            shorts.append({"title": sh["title"], "pick": pick,
                           "hook": {"text": hook, "like": pick[0],
                                    "fx": [{"type": "title", "text": sh.get("hook_fx_en", "")[:40] or sh["title"].upper()[:30],
                                            "at": 0.02, "size": "l"}]}})
        slug = f"{topic['id']}-{lang}"
        out[lang] = {
            "title": d["title_en"] if lang == "en" else d.get("title_vi", d["title_en"]),
            "title_alternatives": d.get("title_alternatives_en", []),
            "thumbnail_text": d.get("thumbnail_text_en" if lang == "en" else "thumbnail_text_vi") or d["thumbnail_text_en"],
            "description_intro": d.get("description_en" if lang == "en" else "description_vi", ""),
            "tags": d.get("tags", []), "main_entity": topic["place"], "related_entities": [],
            "segments": segs, "facts": [{**f, "status": "confirmed"} for f in d["facts"]], "style": "v2",
            "open_questions": [], "why_watch": d["why_watch"], "shorts": shorts,
            "meta": {"channel": topic["build_channel"], "market": lang, "landmark": topic["place"],
                     "country": topic.get("country", ""), "fallback": topic["place"], "slug": slug,
                     "plan_channel": topic["channel"], "topic_id": topic["id"]}}
        flat = allb
    return out


# ----------------------------------------------------------------------------- build + checks

def run_build(script_path: Path, out_rel: str) -> int:
    meta = json.loads(script_path.read_text(encoding="utf-8"))["meta"]
    logf = (_goc() / "07_NHAT_KY") / f"{dt.datetime.now():%Y-%m-%d_%H%M}_{meta['slug']}.log"
    with logf.open("w") as fh:
        return subprocess.call([sys.executable, str(ROOT / "tools" / "dung_v6.py"), "--script", str(script_path),
                                "--channel", meta["channel"], "--out", out_rel, "--landmark", meta["landmark"],
                                "--country", meta.get("country", ""), "--fallback", meta["fallback"], "--market", meta["market"]],
                               stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT, env={**__import__("os").environ,
                                                                                   "STUDIO_WM_FAST": "1", "PYTHONIOENCODING": "utf-8"})


def export_checks(folder: Path) -> tuple[bool, list[str]]:
    from studio.common import media_duration
    notes, ok = [], True
    v = folder / "video.mp4"
    dur = media_duration(v) or 0
    if dur < du_an.VIDEO_MIN_S:
        ok = False
        notes.append(f"Video {dur / 60:.1f} phút (< {du_an.VIDEO_MIN_S / 60:g} phút)")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"I:\s+(-?\d+\.\d) LUFS", r.stderr)
    if m:
        lufs = float(m[-1])
        notes.append(f"Độ lớn {lufs} LUFS")
        if abs(lufs - du_an.LUFS) > 1.5:
            ok = False
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-vf", "blackdetect=d=0.5:pix_th=0.08", "-an",
                        "-f", "null", "-"], capture_output=True, text=True)
    blacks = r.stderr.count("black_start")
    notes.append(f"Đoạn đen > 0,5 s: {blacks}")
    if blacks > 1:
        ok = False
    for f in ("thumbnail.jpg", "DANG-BAI.txt", "CREDITS.txt"):
        if not (folder / f).exists():
            notes.append(f"Thiếu {f}")
    return ok, notes


# ----------------------------------------------------------------------------- main loop

def do_topic(topic: dict, build: bool = True) -> str:
    import storyboard  # tools/storyboard.py
    tid = topic["id"]
    work = path_of("data") / "day-chuyen" / tid
    work.mkdir(parents=True, exist_ok=True)
    status({"dang_lam": tid, "buoc": "nghiên cứu"})
    rfile = work / "research.json"
    if rfile.exists():
        r = json.loads(rfile.read_text(encoding="utf-8"))
        notes, sources = r["notes"], r["sources"]
    else:
        notes, sources = research(topic)
        rfile.write_text(json.dumps({"notes": notes, "sources": sources}, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"[{tid}] nghiên cứu: {len(sources)} nguồn")
    if ai_gemini.local_only():  # anh 17/12: đội tìm thông tin rút bảng dữ kiện trước, đội viết viết từ bảng đó
        ffile = work / "bang-du-kien.txt"
        if not ffile.exists():
            status({"buoc": "đội tìm thông tin"})
            ffile.write_text(doi_kich_ban.fact_sheet(topic, notes, log=log), encoding="utf-8")
        sheet = ffile.read_text(encoding="utf-8")
        write_notes = ("FACT SHEET (FACT | SOURCE_URL), use these first:\n" + sheet + "\n\n" + notes) if sheet else notes
    else:
        write_notes = notes
    draft, feedback = None, ""
    for round_ in range(1, 4):
        status({"buoc": f"viết kịch bản (vòng {round_})"})
        d = write_script(topic, write_notes, sources, feedback, draft)
        d = dedupe(d)
        d = dedupe(expand_short(d, topic, write_notes))
        try:  # the 5-second hook rule: the first line always gets on-screen text at 0 s (common auto-writer miss)
            b0 = d["segments"][0]["beats"][0]
            for k in ("fx_en", "fx_vi"):
                if not any(f.get("type") in ("count", "title", "quote") and float(f.get("at", 0)) <= 0.1
                           for f in b0.get(k) or []):
                    b0.setdefault(k, []).insert(0, {"type": "title", "at": 0, "text": topic["place"].upper(), "size": "l"})
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        problems = fact_gate(d, sources, notes)
        scripts = to_scripts(d, topic)
        paths = {}
        for lang, s in scripts.items():
            p = work / f"script.{lang}.json"
            p.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
            paths[lang] = p
        (work / f"draft-{round_}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        status({"buoc": f"storyboard (vòng {round_})"})
        res = storyboard.check(paths["en"])
        import re as _re
        only_nopic = res["status"] != "PASS" and res["fails"] and all("không tìm được cảnh" in f for f in res["fails"])
        m = _re.search(r"(\d+) câu không tìm được cảnh nào: câu \[([\d, ]+)\]", " ".join(res["fails"]))
        if only_nopic and m and int(m.group(1)) <= 6 and res["minutes"] >= 8.6:
            d = drop_unfilmable(d, [int(x) for x in m.group(2).split(",")])
            scripts = to_scripts(d, topic)
            for lang, sc in scripts.items():
                paths[lang].write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")
            res = storyboard.check(paths["en"])
            log(f"[{tid}] bỏ {m.group(1)} câu không có cảnh, chấm lại: {res['status']} · {res['minutes']} phút")
        fails = res["fails"] + [p for p in problems if p.startswith("Number")][:10]
        # anh 17/12: Wikipedia-only facts mark every episode CAN-SUA; when other sources exist, at least 1/3 must use them
        non_wiki = [x for x in sources if "wikipedia.org" not in x["url"]]
        cited = [f for f in d.get("facts", []) if "wikipedia.org" not in f.get("source_url", "")]
        if non_wiki and len(cited) * 3 < len(d.get("facts", [])):
            fails.append(f"Only {len(cited)} of {len(d.get('facts', []))} facts cite a non-Wikipedia source. Cite the official "
                         f"site or the travel guide ({', '.join(x['url'] for x in non_wiki)}) for at least a third of the "
                         "facts, especially prices, opening hours, rules and visitor tips, and use their exact figures.")
        # anh 17/12: đội chấm điểm theo thang 10 mục (bo-chuan-chat-luong.md): < 9/10 hoặc trượt mục bắt buộc → viết lại
        status({"buoc": f"chấm điểm (vòng {round_})"})
        sc = doi_kich_ban.cham_diem(d, topic, [p for p in problems if p.startswith("Number")])
        (work / f"cham-diem-{round_}.json").write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")
        if not sc["dat"]:
            fails += [f"Score {sc['diem']}/10 (need 9/10 incl. items 1, 2, 3, 7): {x}" for x in sc["sua"]]
        try:  # 19/12 anh: kịch bản mới không được thấp điểm hơn các tập gần nhất cùng kênh
            from studio import nang_cap_kich_ban as nc
            can = nc.diem_can(topic["channel"])
            nc.ghi_diem(tid, topic["channel"], round_, sc, can)
            if sc["dat"] and sc["diem"] < can:
                sc["dat"] = False
                fails += [f"Score {sc['diem']}/10 is below this channel's recent scripts (need {can}/10). {x}" for x in sc["sua"]] \
                    or [f"Score {sc['diem']}/10 is below this channel's recent scripts (need {can}/10)."]
        except Exception as e:  # noqa: BLE001
            log(f"[{tid}] bỏ qua so điểm với tập trước: {str(e)[:80]}")
        log(f"[{tid}] vòng {round_}: storyboard {res['status']} · {res['minutes']} phút · video {res['video_share']:.0%} · "
            f"người {res['people_share']:.0%} · lỗi nguồn {len(problems)} · điểm {sc['diem']}/10")
        if res["status"] == "PASS" and sc["dat"] and not [p for p in problems if p.startswith("Number")] and not [
                x for x in fails if x.startswith("Only ")]:
            break
        draft, feedback = d, "\n".join(f"- {x}" for x in fails)
    else:
        log(f"[{tid}] KHÔNG ĐẠT sau 3 vòng, bỏ qua đề tài (lý do: {feedback[:300]})")
        status({"buoc": "không đạt storyboard"})
        return "fail-storyboard"
    if not build:
        # hand over to the build runner (tools/xoay_vong.py): EN script in the queue, VI script referenced in meta
        en = json.loads(paths["en"].read_text(encoding="utf-8"))
        en["meta"]["vi_script"] = str(paths["vi"])
        en["meta"]["cham_diem"] = {"diem": sc["diem"], "tu": sc["tu"], "vong": round_,
                                   "may_viet": "local:" + __import__("os").environ.get("LOCAL_MODEL", "qwen3:8b")
                                   if ai_gemini.local_only() else "gemini"}
        en["meta"]["out"] = f"KENH/{topic['channel']}/{dt.date.today().isoformat()}_{tid}"
        q = path_of("data") / "kich-ban-nap"  # anh 17/12: every finished script goes to ONE intake folder first
        q.mkdir(parents=True, exist_ok=True)
        (q / f"{dt.datetime.now():%Y%m%d%H%M}_{tid}.json").write_text(json.dumps(en, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"[{tid}] đạt storyboard → đã vào hàng chờ dựng")
        return "da-viet"
    # ---- build: picture once on EN, Vietnamese as a second audio track
    out_rel = f"KENH/{topic['channel']}/{dt.date.today().isoformat()}_{tid}"
    status({"buoc": "dựng hình + giọng Anh"})
    t0 = time.time()
    rc = run_build(paths["en"], out_rel)
    folder = path_of("output") / out_rel
    if rc != 0 or not (folder / "video.mp4").exists():
        log(f"[{tid}] dựng LỖI (rc={rc})")
        return "fail-build"
    status({"buoc": "giọng Việt khớp hình"})
    from studio import am_thanh_phu, voice
    from studio.common import get_channel
    vi = json.loads(paths["vi"].read_text(encoding="utf-8"))
    vi_texts = [b["text"] for g in vi["segments"] for b in g["beats"]]
    try:
        am_thanh_phu.build_track(folder / "video.mp4", folder / "video_timeline.json", vi_texts,
                                 voice.voice_for(get_channel(topic["build_channel"]), "vi"), "vi",
                                 du_an.home("_work", f"vi-{tid}"))
        shutil.rmtree(du_an.home("_work", f"vi-{tid}"), ignore_errors=True)
    except Exception as e:  # noqa: BLE001
        log(f"[{tid}] bản tiếng Việt lỗi: {e}")
    ok, notes_ = export_checks(folder)
    (folder / "KIEM-TRA-XUAT.md").write_text("# Kiểm tra trước khi xuất\n\n" + ("**ĐẠT**" if ok else "**CẦN XEM**") + "\n\n" +
                                             "\n".join(f"- {n}" for n in notes_) + "\n", encoding="utf-8")
    shutil.copy(paths["en"], folder / "kich-ban.en.json")
    shutil.copy(paths["vi"], folder / "kich-ban.vi.json")
    sb = path_of("data") / "storyboard" / f"{tid}-en" / "storyboard.jpg"
    if sb.exists():
        shutil.copy(sb, folder / "storyboard.jpg")
    log(f"[{tid}] XONG {'ĐẠT' if ok else 'CẦN XEM'} sau {(time.time() - t0) / 60:.0f} phút dựng · {folder}")
    return "done" if ok else "done-check"


_last_propose = [0.0]
_os_env = __import__("os").environ


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mot", help="topic id")
    ap.add_argument("--khong-dung", action="store_true")
    ap.add_argument("--nghi", type=int, default=600, help="seconds to wait when the topic list is empty")
    args = ap.parse_args()
    topics_f = path_of("data") / "de-tai.json"
    while True:
        if (path_of("data") / "DUNG-writer.flag").exists() or (path_of("data") / "DUNG.flag").exists():
            time.sleep(60)  # anh paused the writer (Zalo 'dừng đội viết')
            continue
        topics = json.loads(topics_f.read_text(encoding="utf-8"))
        todo = [t for t in topics if (args.mot and t["id"] == args.mot) or (not args.mot and t.get("trang_thai") in (None, "", "cho"))]
        if not todo:
            if args.mot:
                return
            if _os_env.get("STUDIO_DATA_DIR") and time.time() - _last_propose[0] > 3600:  # local writer: propose its own topics
                _last_propose[0] = time.time()
                status({"dang_lam": "", "buoc": "tự đề xuất đề tài (local)"})
                subprocess.run([sys.executable, str(ROOT / "tools" / "de_xuat_de_tai.py"), "--moi-kenh", "2"], cwd=ROOT,
                               timeout=7200, check=False)
                continue
            status({"dang_lam": "", "buoc": "chờ đề tài mới"})
            time.sleep(args.nghi)
            continue
        if args.khong_dung and len(list((path_of("data") / "kich-ban-ra-soat").glob("*.json"))) >= GIU_TOI_DA:
            status({"buoc": f"hàng chờ dựng đủ {GIU_TOI_DA} kịch bản, chờ máy dựng"})
            time.sleep(300)
            continue
        import os as _os
        t = todo[0]
        # claim the topic so a second writer process never takes the same one (anh 17/12: more episodes per day)
        topics = json.loads(topics_f.read_text(encoding="utf-8"))
        cur = next((x for x in topics if x["id"] == t["id"]), None)
        if not cur or cur.get("trang_thai") not in (None, "", "cho"):
            time.sleep(5)
            continue
        cur["trang_thai"] = f"dang-viet-{_os.getpid()}"
        topics_f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
        ch = CHANNELS[t["channel"]]
        t.update({"build_channel": ch[0], "channel_style": ch[1]})
        log(f"BẮT ĐẦU {t['id']}: {t['place']} — {t['angle']} ({t['channel']})")
        if not t.get("generic_ok"):
            try:
                sys.path.insert(0, str(ROOT / "tools"))
                import kiem_hinh
                fc = kiem_hinh.du_canh(t.get("wiki_hint") and t["place"] or t["place"], t.get("country", ""))
            except Exception as e:  # noqa: BLE001
                fc = {"ok": True, "clips": "?", "people": "?"}
                log(f"[{t['id']}] chưa đếm được cảnh ({e}); vẫn viết, cổng sau sẽ chặn")
            if not fc["ok"]:
                log(f"[{t['id']}] BỎ QUA: chỉ có {fc['clips']} clip thật mang tên nơi này ({fc['people']} có người); cần ≥ 20 và ≥ 4")
                topics = json.loads(topics_f.read_text(encoding="utf-8"))
                for x in topics:
                    if x["id"] == t["id"]:
                        x["trang_thai"] = "thieu-canh"
                topics_f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
                continue
        try:
            res = do_topic(t, build=not args.khong_dung)
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "Gemini" in msg or "Timeout" in type(e).__name__ or "timed out" in msg:
                # quota / overload: not a broken system — keep the topic waiting and try again later
                log(f"[{t['id']}] Gemini chưa dùng được ({msg[:120]}); thử lại sau 20 phút")
                topics = json.loads(topics_f.read_text(encoding="utf-8"))  # 18/12: give the topic back, not left claimed
                for x in topics:
                    if x["id"] == t["id"] and str(x.get("trang_thai", "")).startswith("dang-viet"):
                        x["trang_thai"] = "cho"
                topics_f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
                status({"buoc": "chờ Gemini (hết hạn mức hoặc quá tải)"})
                time.sleep(1200)
                continue
            res = "error"
            log(f"[{t['id']}] LỖI: {e}\n{traceback.format_exc()[-1500:]}")
            time.sleep(60)
        topics = json.loads(topics_f.read_text(encoding="utf-8"))
        for x in topics:
            if x["id"] == t["id"]:
                x["trang_thai"] = res
                x["xong_luc"] = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
        topics_f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
        status({"lan_cuoi": {t["id"]: res}})
        if args.mot:
            return


if __name__ == "__main__":
    main()
