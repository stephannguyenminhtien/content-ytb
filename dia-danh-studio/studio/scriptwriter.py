"""Research (once per topic, with web search) + localized script per market."""
from __future__ import annotations

from . import ai
from .common import ROOT, landmark_key, load_settings, log, path_of, read_json, write_json

FRAMEWORK = (ROOT / "prompts" / "nlp_eeat_framework.md").read_text(encoding="utf-8")

SHOT_TYPES = ["aerial", "wide", "medium", "close", "detail", "beauty"]

SHOT = {
    "type": "object",
    "properties": {
        "shot_type": {"type": "string", "enum": SHOT_TYPES,
                      "description": "aerial=flycam/drone, wide=toàn, medium=trung, close=cận, "
                                     "detail=đặc tả, beauty=cảnh đẹp chuyển cảnh (hoàng hôn, timelapse)"},
        "query": {"type": "string", "description": "ENGLISH stock-footage search phrase for this exact shot"},
    },
    "required": ["shot_type", "query"],
    "additionalProperties": False,
}

CLUSTER_SHOT = {
    "type": "object",
    "properties": {
        "shot_type": {"type": "string", "enum": SHOT_TYPES},
        "query": {"type": "string", "description": "Another view of the SAME subject (English search phrase, "
                                                   "or 'File:...' / 'Category:...' on Wikimedia Commons)"},
    },
    "required": ["shot_type", "query"],
    "additionalProperties": False,
}

BEAT = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "description": "1-2 spoken sentences (about 4-9 seconds). Beats of a segment "
                                                  "joined with spaces = the segment narration"},
        "shot_type": {"type": "string", "enum": SHOT_TYPES, "description": "Main shot size of this beat"},
        "query": {"type": "string", "description": "What is ON SCREEN while this beat is spoken: the exact subject "
                                                   "the sentence names (person, object, place, map), in English. "
                                                   "Named things: Wikimedia Commons 'File:...' or 'Category:...' "
                                                   "or a precise search phrase. Generic things: stock phrase."},
        "source": {"type": "string", "enum": ["wikimedia", "pixabay", "any"],
                   "description": "wikimedia for named people/objects/sites/maps; pixabay for generic scenery"},
        "match": {"type": "array", "items": {"type": "string"},
                  "description": "1-3 English words that MUST appear in the asset title/tags (the subject)"},
        "overlay": {"type": "string", "description": "On-screen number/name/year said in this beat "
                                                     "(e.g. '146 m', 'Merer · Wadi al-Jarf · 2013'); empty if none"},
        "cluster": {"type": "array", "items": CLUSTER_SHOT,
                    "description": "Optional 2-3 views of the same subject for the cut (wide -> medium -> close)"},
    },
    "required": ["text", "shot_type", "query", "source", "match", "overlay"],
    "additionalProperties": False,
}

SEGMENT = {
    "type": "object",
    "properties": {
        "heading": {"type": "string", "description": "Short chapter title in the market language"},
        "narration": {"type": "string", "description": "Voice-over text = all beat texts joined with spaces"},
        "beats": {"type": "array", "items": BEAT,
                  "description": "The narration cut into beats of 1-2 sentences, each with its own picture"},
        "nlp_techniques": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["heading", "narration", "beats", "nlp_techniques"],
    "additionalProperties": False,
}

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "title_alternatives": {"type": "array", "items": {"type": "string"}},
        "thumbnail_text": {"type": "string", "description": "Max 4 words (Japanese: max 10 characters)"},
        "description_intro": {"type": "string", "description": "2-3 sentences answering the search intent"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "main_entity": {"type": "string"},
        "related_entities": {"type": "array", "items": {"type": "string"}},
        "segments": {"type": "array", "items": SEGMENT},
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "claim": {"type": "string"},
                    "status": {"type": "string", "enum": ["confirmed", "hypothesis", "legend", "estimate"]},
                    "source_url": {"type": "string"},
                    "source_name": {"type": "string"},
                },
                "required": ["claim", "status", "source_url", "source_name"],
                "additionalProperties": False,
            },
        },
        "shorts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "narration": {"type": "string", "description": "30-50 seconds, hook in first sentence"},
                    "beats": {"type": "array", "items": BEAT},
                },
                "required": ["title", "narration", "beats"],
                "additionalProperties": False,
            },
        },
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "title_alternatives", "thumbnail_text", "description_intro", "tags",
                 "main_entity", "related_entities", "segments", "facts", "shorts", "open_questions"],
    "additionalProperties": False,
}

RESEARCH_SYSTEM = """You are a meticulous fact researcher for documentary YouTube videos about world landmarks.
Search the web and produce research notes in English. Rules:
- Prefer primary and authoritative sources (official sites, UNESCO, government agencies, peer-reviewed work,
  museums, named experts). Wikipedia only for orientation, never as the only source.
- Every fact line MUST end with its source URL and the source's date/year if visible.
- Label each fact: CONFIRMED / HYPOTHESIS / LEGEND / ESTIMATE. Record conflicts between sources explicitly.
- Include sensory details and attributed quotes (traveler, resident, researcher) ONLY from sources.
- Never invent anything. If something is unknown, list it under OPEN QUESTIONS.
Output format (plain text):
FACTS:
- [LABEL] fact ... | source: URL | date
QUOTES:
- "quote" — who, role | source: URL
SENSORY:
- detail | source: URL
CONFLICTS:
- ...
OPEN QUESTIONS:
- ...
FOOTAGE IDEAS (English search phrases):
- ...
"""


def research(topic: dict, channel: dict) -> dict:
    """Research once per (landmark, channel angle); cached on disk so all markets reuse it."""
    s = load_settings()["ai"]
    key = landmark_key(topic["landmark"], topic["country"])
    cache = path_of("cache") / "research" / f"{channel['id']}__{key}.json"
    cached = read_json(cache)
    if cached:
        log("Dùng lại ghi chú nghiên cứu đã có (không tốn thêm token).")
        return cached
    user = (
        f"Landmark: {topic['landmark']} ({topic['country']})\n"
        f"Channel core question: {channel['question']}\n"
        f"Specific angle (Vietnamese): {topic['angle']}\n"
        f"Preferred source types: {channel['eeat_sources']}\n"
        "Collect 15-30 facts that answer the angle, plus quotes, sensory details, conflicts, open questions."
    )
    notes, sources = ai.research_with_web(s["research_model"], RESEARCH_SYSTEM, user, s["max_web_searches"])
    data = {"topic": topic, "notes": notes, "sources": sources}
    write_json(cache, data)
    return data


def target_length(channel: dict, market: dict) -> tuple[int, int]:
    lo, hi = channel.get("long_minutes", [8, 15])
    speed = market["speed_per_min"]
    return lo * speed, hi * speed


def write_script(topic: dict, channel: dict, market_id: str, research_data: dict) -> dict:
    settings = load_settings()
    market = settings["markets"][market_id]
    lo, hi = target_length(channel, market)
    unit = "words" if market["unit"] == "words" else "characters"
    n_shorts = int(channel.get("shorts_per_video", 2))

    # System prompt is identical for every call -> cached by the API.
    system = FRAMEWORK
    user = f"""CHANNEL: {channel['name']}
CORE QUESTION (only answer this): {channel['question']}
WHY VIEWERS MUST WATCH (promise to deliver): {channel['why_watch']}
AUDIENCE: {channel['audience']}
TONE: {channel['tone']}
STRUCTURE: {channel['structure']}
MUST NOT: {channel['must_not']}
NLP FOCUS (mandatory techniques): {channel['nlp_focus']}

TARGET MARKET: {market['country']}
WRITE EVERYTHING (narration, title, tags, thumbnail text, headings) IN: {market['language']}
LOCALIZATION: {market['units_note']}
LENGTH: total narration {lo}-{hi} {unit}. First segment = hook (max 15 seconds of speech).
PICTURE = WORDS (beats): cut every segment's narration into beats of 1-2 sentences (about 4-9 seconds each).
For EACH beat name the picture that shows exactly what that sentence talks about: the person, object, document,
map, site or number it names — not a generic view of the landmark. Named things (people, artefacts, papyri,
quarries, museum objects, maps) → source "wikimedia" with an exact 'File:...' or 'Category:...' or a precise
search phrase; generic scenery (river, desert, the landmark itself, boats, bread) → source "pixabay".
"match" = the 1-3 English words that must appear in the asset's title or tags. If nothing filmable exists
(a statistic, a quote), still give the closest true subject and put the number/quote in "overlay": the editor
then shows a text card instead of an unrelated picture. Never write a beat whose picture could be any place.
Give "cluster" (2-3 views of the SAME subject: wide → medium → close) when such views exist; the editor cuts
them so neighbouring shots always change angle. The first beat of each segment opens on an aerial or wide view.
Beat texts joined with single spaces must equal the segment narration exactly.
SHORTS: {n_shorts} standalone vertical Shorts, each 30-50 seconds, each with its own hook, also cut into beats.

TOPIC: {topic['landmark']} ({topic['country']})
ANGLE: {topic['angle']}

RESEARCH NOTES (the ONLY allowed source of facts; copy source URLs exactly):
{research_data['notes']}
"""
    log(f"Viết kịch bản [{market_id}] — {topic['landmark']}")
    return ai.ask_json(settings["ai"]["script_model"], system, user, SCRIPT_SCHEMA, max_tokens=48000)
