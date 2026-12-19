"""End-to-end: topic → research → (per market) script → check → voice → footage → video → shorts → kit."""
from __future__ import annotations

import datetime as dt
import shutil

from . import assemble, beats, eeat_check, footage, package, planner, scriptwriter, voice
from .common import get_channel, load_settings, log, path_of, require_ffmpeg, slugify, write_json


def produce_market(topic: dict, channel: dict, market_id: str, research_data: dict, base_dir,
                   script: dict | None = None) -> dict:
    settings = load_settings()
    market = settings["markets"][market_id]
    font_script = market.get("font_key", "latin")
    folder = base_dir / market_id
    work = folder / "_work"
    (folder / "shorts").mkdir(parents=True, exist_ok=True)

    script = script or scriptwriter.write_script(topic, channel, market_id, research_data)
    write_json(folder / "script.json", script)
    report = eeat_check.check(script, channel, market_id, research_data)
    log(f"[{market_id}] Tự kiểm E-E-A-T/NLP: {report['status']} {report['issues'] or ''}")

    v = voice.voice_for(channel, market_id)
    max_line = 26 if market_id == "ja" else 70
    if any(beats.has_beats(s) for s in script["segments"]):
        return _produce_beats(topic, channel, market_id, script, report, v, folder, work, max_line)

    # ---- long video ----
    parts, srt_rows, starts, t = [], [], [], 0.0
    for i, seg in enumerate(script["segments"]):
        audio = work / f"voice_{i:02d}.mp3"
        dur = voice.synthesize(seg["narration"], audio, v)
        parts.append({"audio": audio, "duration": dur, "heading": seg["heading"]})
        starts.append(t)
        srt_rows += voice.timed_lines(seg["narration"], t, dur, market_id, max_line)
        t += dur + assemble.SEGMENT_GAP
    srt = folder / "subtitles.srt"
    voice.write_srt(srt_rows, srt)

    clusters = footage.gather(script["segments"], topic["landmark"], "landscape")
    assemble.build(parts, clusters, "landscape", channel.get("music_mood", ""), srt, work / "long",
                   folder / "video.mp4", font_script)
    first = next((a for cl in clusters for a in cl if a["shot_type"] in ("aerial", "wide", "beauty")), None)
    first = first or next((a for cl in clusters for a in cl), None)
    assemble.thumbnail(first, script["thumbnail_text"], channel.get("thumbnail_style", {}),
                       folder / "thumbnail.jpg", font_script)

    # ---- shorts ----
    shorts_meta = []
    for k, sh in enumerate(script["shorts"], 1):
        audio = work / f"short_{k}.mp3"
        dur = voice.synthesize(sh["narration"], audio, v)
        s_srt = folder / "shorts" / f"short_{k}.srt"
        voice.write_srt(voice.timed_lines(sh["narration"], 0, dur, market_id, 18 if market_id == "ja" else 36), s_srt)
        s_clusters = footage.gather([sh], topic["landmark"], "portrait")
        assemble.build([{"audio": audio, "duration": dur, "heading": sh["title"]}], s_clusters, "portrait",
                       channel.get("music_mood", ""), s_srt, work / f"short{k}", folder / "shorts" / f"short_{k}.mp4",
                       font_script)
        shorts_meta.append(sh)

    chapter_rows = package.chapters(starts, [s["heading"] for s in script["segments"]])
    desc = package.description(script, market_id, chapter_rows, package.credits_of(clusters))
    package.write_kit(folder, script, market_id, report, desc, shorts_meta)
    shutil.rmtree(work, ignore_errors=True)
    log(f"[{market_id}] Xong: {folder}")
    return {"market": market_id, "status": report["status"], "folder": str(folder), "title": script["title"]}


def _produce_beats(topic: dict, channel: dict, market_id: str, script: dict, report: dict, v: dict,
                   folder, work, max_line: int) -> dict:
    """Beat-synced edit: picture follows each sentence, shots grouped in clusters that change angle."""
    for seg in script["segments"] + script.get("shorts", []):
        if beats.has_beats(seg):
            seg["narration"] = beats.narration_of(seg)
    flt = footage.tag_filter(topic.get("country", ""))
    mood = channel.get("music_mood", "")
    from . import style_v2
    style = "v2" if style_v2.enabled(script) else "v1"
    res = beats.build(script["segments"], v, market_id, "landscape", mood, flt, work / "long",
                      folder / "video.mp4", folder / "subtitles.srt", max_line, topic["landmark"], style=style)
    assemble.thumbnail(res["first_asset"], script["thumbnail_text"], channel.get("thumbnail_style", {}),
                       folder / "thumbnail.jpg", "latin")
    shorts_meta, shorts_stats = [], []
    for k, sh in enumerate(script.get("shorts", []), 1):
        if not beats.has_beats(sh):
            continue
        r = beats.build([sh], v, market_id, "portrait", mood, flt, work / f"short{k}",
                        folder / "shorts" / f"short_{k}.mp4", folder / "shorts" / f"short_{k}.srt",
                        18 if market_id == "ja" else 36, topic["landmark"], style=style)
        shorts_meta.append(sh)
        shorts_stats.append(r["stats"])
    chapter_rows = package.chapters(res["seg_starts"], [s["heading"] for s in script["segments"]])
    desc = package.description(script, market_id, chapter_rows, package.credits_of(res["credits"]))
    package.write_kit(folder, script, market_id, report, desc, shorts_meta)
    write_json(folder / "edit-stats.json", {"long": res["stats"], "shorts": shorts_stats})
    shutil.rmtree(work, ignore_errors=True)
    log(f"[{market_id}] Xong: {folder}")
    return {"market": market_id, "status": report["status"], "folder": str(folder), "title": script["title"],
            "stats": res["stats"]}


def make(channel_id: str, markets: list[str] | None = None) -> list[dict]:
    require_ffmpeg()
    channel = get_channel(channel_id)
    markets = markets or channel.get("markets", ["vi"])
    topic = planner.pop_topic(channel_id)
    if not topic:
        log("Hàng chờ trống → tự lên ý tưởng mới.")
        planner.plan(channel_id, 5)
        topic = planner.pop_topic(channel_id)
    if not topic:
        raise SystemExit("Không có chủ đề hợp lệ.")
    log(f"Kênh {channel['name']} — chủ đề: {topic['landmark']} ({topic['country']}) — {topic['angle']}")

    research_data = scriptwriter.research(topic, channel)
    base = path_of("output") / channel_id / f"{dt.date.today().isoformat()}_{slugify(topic['landmark'])}"
    write_json(base / "topic.json", topic)
    results = []
    for m in markets:
        try:
            results.append(produce_market(topic, channel, m, research_data, base))
        except Exception as e:  # one market failing must not lose the others
            log(f"[{m}] LỖI: {e}")
            results.append({"market": m, "status": "ERROR", "error": str(e)})
    planner.register(channel_id, topic, topic["working_title_vi"])
    write_json(base / "ket-qua.json", results)
    return results


def make_all(markets: list[str] | None = None) -> None:
    from .common import load_channels
    _, channels = load_channels()
    for ch in channels:
        try:
            make(ch["id"], markets)
        except Exception as e:
            log(f"Kênh {ch['id']} lỗi: {e}")


def render_from_script(script_path: str, channel_id: str, market_id: str, landmark: str, country: str = "") -> dict:
    """Build a video from a ready-made script JSON (no Claude API call)."""
    import json
    from pathlib import Path
    require_ffmpeg()
    channel = get_channel(channel_id)
    script = json.loads(Path(script_path).read_text(encoding="utf-8"))
    urls = " ".join(f["source_url"] for f in script.get("facts", []))
    research_data = {"notes": urls, "sources": []}
    topic = {"landmark": landmark, "country": country, "angle": script["title"]}
    base = path_of("output") / channel_id / f"{dt.date.today().isoformat()}_{slugify(landmark)}"
    return produce_market(topic, channel, market_id, research_data, base, script=script)
