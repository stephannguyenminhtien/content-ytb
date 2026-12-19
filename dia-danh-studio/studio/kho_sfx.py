"""Sound-effect library (anh 18/12: no background music; voice + SFX only).

Library: settings paths.sfx (NAS 02_SFX), built by tools/tai_kho_sfx.py from BigSoundBank (CC0, not registered in
Content ID per https://bigsoundbank.com/licenses.html). danh-muc.json lists every file:
  [{"file": "AMB/0100.mp3", "cat": "AMB", "title": "Forest", "text": "...", "duration": 61.2,
    "license": "CC0 1.0", "page": "https://bigsoundbank.com/forest-s0100.html"}]

Two uses in the mix:
  - cue_file(name, k): a whoosh / boom for a cue (chapter card, flash, beat sfx), varied across the video.
  - beds(beats, total): one quiet ambience bed per section, chosen from the section's words (sea, market, temple...).
Both are written into <video>_mix.json so the second-language track is mixed from the very same files.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from .common import ROOT, load_settings, log

# section words -> ambience categories / title words (first match wins)
BED_RULES: list[tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = [
    (("rain", "storm", "monsoon", "typhoon"), ("RAIN",), ()),
    (("market", "bazaar", "street food", "vendor", "crowd", "festival", "procession", "stall"),
     ("AMB", "CRWD"), ("market", "pedestrian", "street", "crowd", "square")),
    (("temple", "pagoda", "shrine", "church", "cathedral", "monastery", "monk", "prayer", "bell"),
     ("BELL", "AMB"), ("bell", "church", "temple", "chime")),
    (("beach", "sea", "ocean", "coast", "wave", "harbour", "harbor", "port", "bay", "island", "reef"),
     ("WATR", "AMB"), ("sea", "wave", "beach", "ocean", "surf", "harbour", "port")),
    (("river", "canal", "boat", "ferry", "lagoon", "lake", "waterfall"),
     ("WATR", "BOAT", "AMB"), ("river", "stream", "water", "boat", "canal", "lake")),
    (("forest", "jungle", "garden", "park", "mountain", "valley", "village", "rice", "field", "countryside"),
     ("AMB", "BIRD"), ("forest", "bird", "countryside", "nature", "field", "garden")),
    (("train", "station", "railway", "metro"), ("TRN", "AMB"), ("train", "station")),
    (("snow", "winter", "glacier", "alps", "ice"), ("AMB", "AIR"), ("wind", "snow", "mountain")),
    (("desert", "dune", "canyon", "sahara"), ("AIR", "AMB"), ("wind", "desert")),
    (("city", "street", "traffic", "downtown", "square", "town", "alley", "night"),
     ("AMB", "CRWD"), ("city", "street", "town", "traffic", "square")),
]
DEFAULT_BED = (("AMB",), ("city", "town", "street", "countryside"))
CUE_RULES = {"whoosh": (("SWSH",), 0.2, 2.5), "boom": (("DSGN", "EXPL"), 0.5, 4.0), "ding": (("BELL",), 0.3, 6.0)}
BED_VOLUME = 0.30  # before ducking under the voice (sidechain in the mix)


def base() -> Path | None:
    rel = (load_settings().get("paths") or {}).get("sfx")
    if not rel:
        return None
    p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    try:
        return p if (p / "danh-muc.json").exists() else None
    except OSError:  # NAS down
        return None


def catalog() -> list[dict]:
    b = base()
    if not b:
        return []
    try:
        rows = json.loads((b / "danh-muc.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for r in rows:
        if str(r.get("license", "")).upper().startswith(("CC0", "PUBLIC DOMAIN")) and not r.get("cam"):
            out.append({**r, "path": str(b / r["file"])})
    return out


def _synth(name: str) -> str:
    """Our own synthesized boom / whoosh; any other cue name (e.g. 'ding' from a script) falls back to the whoosh."""
    from .style_v2 import ensure_assets
    ensure_assets()
    return str(ROOT / "assets" / "sfx" / f"{name if name in ('boom', 'whoosh') else 'whoosh'}.wav")


def cue_files(cues: list[tuple[float, str]], seed: str) -> list[str]:
    """One file per cue: library whooshes/impacts, not the same one twice in a row; synthesized ones as fallback."""
    rows = catalog()
    rnd = random.Random(f"cue:{seed}")
    out, last = [], {}
    for _, name in cues:
        cats, lo, hi = CUE_RULES.get(name, ((), 0, 0))
        pool = [r for r in rows if r["cat"] in cats and lo <= float(r.get("duration") or 0) <= hi]
        if not pool:
            out.append(_synth(name))
            continue
        pick = rnd.choice(pool)
        if len(pool) > 1 and pick["path"] == last.get(name):
            pick = rnd.choice([r for r in pool if r["path"] != last.get(name)])
        last[name] = pick["path"]
        out.append(pick["path"])
    return out


OFF_TOPIC = ("supermarket", "stable", "goat", "sheep", "cow", "cows", "pig", "farm", "henhouse", "barn", "garage",
             "parking", "highway", "construction", "factory", "hospital", "apartment", "house", "office", "industry",
             "workshop", "chainsaw", "school", "playground", "toilet", "kitchen", "applause", "stadium", "cheering",
             "boo", "concert", "audience")


def _has(text: str, words) -> bool:
    t = _words(text)
    return any(f" {w} " in t or f" {w}s " in t for w in words)


def _off(r: dict) -> bool:
    return _has(r["title"], OFF_TOPIC)


def _pool(rows: list[dict], cats, title_words) -> list[dict]:
    """Category order is preference order; a title match beats a description match."""
    for c in cats:
        cand = [r for r in rows if r["cat"] == c and not _off(r)]
        pool = ([r for r in cand if _has(r["title"], title_words)]
                or [r for r in cand if _has(r.get("text", ""), title_words)])
        if pool:
            return pool
    return []


def _words(text: str) -> str:
    return " " + re.sub(r"[^a-z ]+", " ", text.lower()) + " "


def beds(beats: list[dict], total: float, seed: str) -> list[dict]:
    """[{start, end, path, title}] — one ambience per section (beats grouped by 'seg')."""
    rows = [r for r in catalog() if float(r.get("duration") or 0) >= 20]
    if not rows or not beats:
        return []
    rnd = random.Random(f"bed:{seed}")
    groups: dict[int, list[dict]] = {}
    for b in beats:
        groups.setdefault(b["seg"], []).append(b)
    out, used = [], []
    keys = sorted(groups)
    for i, s in enumerate(keys):
        g = groups[s]
        start = g[0]["start"]
        end = groups[keys[i + 1]][0]["start"] if i + 1 < len(keys) else total
        text = _words(" ".join([g[0].get("heading", "")] + [b["beat"].get("text", "") + " " +
                                                           str(b["beat"].get("query", "")) for b in g]))
        cats, title_words = DEFAULT_BED
        for words, c, t in BED_RULES:
            if any(f" {w}" in text for w in words):
                cats, title_words = c, t
                break
        pool = _pool(rows, cats, title_words)
        if not pool:  # nothing fits the words: a neutral town/countryside bed, never a random odd one
            pool = _pool(rows, DEFAULT_BED[0], DEFAULT_BED[1])
        pool = pool or [r for r in rows if r["cat"] == "AMB" and not _off(r)]
        fresh = [r for r in pool if r["path"] not in used[-3:]] or pool
        pick = rnd.choice(fresh)
        used.append(pick["path"])
        out.append({"start": round(start, 3), "end": round(end, 3), "path": pick["path"], "title": pick["title"]})
    log("Nền âm: " + " · ".join(f"{b['title']}" for b in out))
    return out


def bed_filters(bed_list: list[dict], first_idx: int, total: float) -> tuple[list[str], list[str], str | None]:
    """ffmpeg inputs + filter parts for the beds, mixed into one [beds] stream (None when there are none)."""
    if not bed_list:
        return [], [], None
    inputs, parts, labels = [], [], []
    for k, b in enumerate(bed_list):
        idx = first_idx + k
        dur = max(1.0, min(total, b["end"]) - b["start"])
        ms = int(b["start"] * 1000)
        fade = min(1.5, dur / 4)
        inputs += ["-stream_loop", "-1", "-i", b["path"]]
        parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.3f},asetpts=N/SR/TB,"
                     f"volume={BED_VOLUME},afade=t=in:d={fade:.2f},afade=t=out:st={max(0.0, dur - fade):.2f}:d={fade:.2f},"
                     f"adelay={ms}|{ms}[bd{k}]")
        labels.append(f"[bd{k}]")
    if len(labels) == 1:
        parts.append(f"{labels[0]}anull[beds]")
    else:
        parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0[beds]")
    return inputs, parts, "[beds]"


def layers(music: str | None, music_at: float, bed_list: list[dict], cues: list, cue_paths: list[str] | None,
           total: float, idx: int) -> tuple[list[str], list[str], list[str], int]:
    """Everything under the voice: music (if ever on), ambience beds (ducked), cue SFX.
    Returns (inputs, filter parts, labels to mix, number of [keyN] voice copies the parts need)."""
    inputs, parts, labels, keys = [], [], [], 0
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        ms = int(float(music_at) * 1000)
        parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.32,"
                     f"atrim=0:{max(1.0, total - float(music_at)):.3f},afade=t=in:d=1.2,"
                     f"afade=t=out:st={max(0.0, total - float(music_at) - 3):.2f}:d=3,adelay={ms}|{ms}[mraw];"
                     f"[mraw][key{keys}]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[mus]")
        labels.append("[mus]")
        keys += 1
        idx += 1
    bi, bp, lab = bed_filters(bed_list, idx, total)
    if lab:
        inputs += bi
        parts += bp
        parts.append(f"{lab}[key{keys}]sidechaincompress=threshold=0.03:ratio=6:attack=30:release=500[bedd]")
        labels.append("[bedd]")
        keys += 1
        idx += len(bed_list)
    for k, (t, name) in enumerate(list(cues)[:120]):
        path = cue_paths[k] if cue_paths and k < len(cue_paths) and Path(cue_paths[k]).exists() else _synth(name)
        lib = not path.startswith(str(ROOT / "assets"))
        vol = ({"boom": 0.5, "ding": 0.35}.get(name, 0.45)) if lib else (0.55 if name == "boom" else 0.35)
        inputs += ["-i", path]
        ms = int(float(t) * 1000)
        parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:3,volume={vol},"
                     f"adelay={ms}|{ms}[s{k}]")
        labels.append(f"[s{k}]")
        idx += 1
    return inputs, parts, labels, keys


def voice_split(src: str, pre: str, keys: int) -> tuple[str, list[str]]:
    """First filter part: the voice, split into [vo] + one [keyN] per ducked layer (a sink when none)."""
    n = max(1, keys)
    head = f"{src}{pre},asplit={n + 1}[vo]" + "".join(f"[key{i}]" for i in range(n))
    return head, ([] if keys else ["[key0]anullsink"])
