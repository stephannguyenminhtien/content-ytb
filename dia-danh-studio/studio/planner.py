"""Topic planning + cross-channel de-duplication registry."""
from __future__ import annotations

import datetime as dt
import difflib

from . import ai
from .common import (get_channel, landmark_key, load_channels, load_settings, log, path_of,
                     read_json, write_json)

TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "landmark": {"type": "string", "description": "Official/English name"},
                    "landmark_vi": {"type": "string"},
                    "country": {"type": "string", "description": "English country name"},
                    "angle": {"type": "string", "description": "Specific question this video answers, in Vietnamese"},
                    "working_title_vi": {"type": "string"},
                    "why_watch": {"type": "string", "description": "One sentence: why a viewer must watch, Vietnamese"},
                    "search_demand_note": {"type": "string"},
                },
                "required": ["landmark", "landmark_vi", "country", "angle", "working_title_vi",
                             "why_watch", "search_demand_note"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["topics"],
    "additionalProperties": False,
}


# ---------------- registry ----------------

def registry_path():
    return path_of("data") / "registry.json"


def load_registry() -> list[dict]:
    return read_json(registry_path(), [])


def is_allowed(channel: dict, key: str, title: str, registry: list[dict], today: dt.date) -> tuple[bool, str]:
    cooldown = int(channel.get("cooldown_days", 180))
    same_repeat = int(channel.get("same_channel_repeat_days", 365))
    for r in registry:
        used = dt.date.fromisoformat(r["date"])
        age = (today - used).days
        if r["key"] == key:
            if r["channel"] != channel["id"] and age < cooldown:
                return False, f"kênh {r['channel']} đã dùng {age} ngày trước (chờ {cooldown})"
            if r["channel"] == channel["id"] and age < same_repeat:
                return False, f"kênh này đã làm {age} ngày trước"
        if difflib.SequenceMatcher(None, r["title"].lower(), title.lower()).ratio() > 0.8:
            return False, f"tiêu đề quá giống video '{r['title']}'"
    return True, ""


def register(channel_id: str, topic: dict, title: str) -> None:
    reg = load_registry()
    reg.append({
        "key": landmark_key(topic["landmark"], topic["country"]),
        "landmark": topic["landmark"], "country": topic["country"],
        "channel": channel_id, "title": title, "date": dt.date.today().isoformat(),
    })
    write_json(registry_path(), reg)


# ---------------- queue ----------------

def queue_path(channel_id: str):
    return path_of("data") / "queue" / f"{channel_id}.json"


def load_queue(channel_id: str) -> list[dict]:
    return read_json(queue_path(channel_id), [])


def pop_topic(channel_id: str) -> dict | None:
    q = load_queue(channel_id)
    if not q:
        return None
    topic = q.pop(0)
    write_json(queue_path(channel_id), q)
    return topic


def plan(channel_id: str, count: int = 10) -> list[dict]:
    """Ask Claude for topic ideas, filter against registry + queues of ALL channels."""
    channel = get_channel(channel_id)
    _, channels = load_channels()
    settings = load_settings()
    registry = load_registry()
    today = dt.date.today()

    # Everything already used or queued anywhere: send compactly so the model avoids it.
    taken = {r["key"] for r in registry}
    for ch in channels:
        for t in load_queue(ch["id"]):
            taken.add(landmark_key(t["landmark"], t["country"]))
    taken_list = ", ".join(sorted(taken)) or "(none yet)"

    others = "\n".join(f"- {c['name']}: {c['question']}" for c in channels if c["id"] != channel_id)
    system = (
        "You are the content strategist of a 10-channel YouTube network about world landmarks. "
        "Propose topics ONLY for the assigned channel. Each topic must answer that channel's core "
        "question and must not fit better on another channel. Prefer places with strong global search "
        "interest and enough free stock footage (Pexels/Pixabay/Wikimedia). Write Vietnamese fields in Vietnamese."
    )
    user = (
        f"Assigned channel: {channel['name']}\nCore question: {channel['question']}\n"
        f"Why viewers watch: {channel['why_watch']}\nPillars: {channel['pillars']}\n"
        f"Must NOT do: {channel['must_not']}\n\nOther channels (stay out of their lane):\n{others}\n\n"
        f"Landmark keys already used or queued (avoid them): {taken_list}\n\n"
        f"Propose {count + 5} distinct topics across different continents."
    )
    result = ai.ask_json(settings["ai"]["plan_model"], system, user, TOPIC_SCHEMA, max_tokens=16000)

    queue = load_queue(channel_id)
    accepted = []
    for t in result["topics"]:
        key = landmark_key(t["landmark"], t["country"])
        if key in taken:
            continue
        ok, why = is_allowed(channel, key, t["working_title_vi"], registry, today)
        if not ok:
            log(f"Bỏ '{t['landmark']}': {why}")
            continue
        taken.add(key)
        accepted.append(t)
        if len(accepted) >= count:
            break
    queue.extend(accepted)
    write_json(queue_path(channel_id), queue)
    log(f"{channel['name']}: thêm {len(accepted)} chủ đề, hàng chờ còn {len(queue)}.")
    return accepted


def add_manual(channel_id: str, landmark: str, country: str, angle: str) -> dict:
    """Add a topic by hand (no AI cost)."""
    channel = get_channel(channel_id)
    key = landmark_key(landmark, country)
    ok, why = is_allowed(channel, key, angle, load_registry(), dt.date.today())
    if not ok:
        raise SystemExit(f"Không thêm được: {why}")
    topic = {"landmark": landmark, "landmark_vi": landmark, "country": country, "angle": angle,
             "working_title_vi": angle, "why_watch": channel["why_watch"], "search_demand_note": "manual"}
    q = load_queue(channel_id)
    q.append(topic)
    write_json(queue_path(channel_id), q)
    return topic
