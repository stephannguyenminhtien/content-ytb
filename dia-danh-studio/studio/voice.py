"""Text-to-speech per segment + subtitle timing."""
from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path

import requests

from .common import ROOT, load_channels, load_settings, log, media_duration, run


def voice_for(channel: dict, market_id: str) -> dict:
    """Resolve engine + voice for this channel in this market (see settings.yaml > markets.*.engine)."""
    settings = load_settings()
    market = settings["markets"][market_id]
    v = channel.get("voice", {})
    gender = v.get("gender", "female")
    engine = market.get("engine") or settings["voice"].get("engine", "edge")
    _, channels = load_channels()
    idx = next((i for i, c in enumerate(channels) if c["id"] == channel["id"]), 0)
    clone = ROOT / "assets" / "voices" / f"{channel['id']}.wav"
    clone_default = ROOT / "assets" / "voices" / "default.wav"
    return {
        "engine": engine, "market": market_id, "gender": gender, "channel_index": idx,
        "name": market["voices"][gender],                       # edge-tts voice
        "rate": v.get("rate", "+0%"), "pitch": v.get("pitch", "+0Hz"),
        "google": (market.get("google_voices") or {}).get(gender),
        "kokoro": (market.get("kokoro_voices") or {}).get(gender),
        "kokoro_lang": market.get("kokoro_lang"),
        "elevenlabs": (market.get("elevenlabs_voices") or {}).get(gender) or os.environ.get("ELEVENLABS_VOICE_ID"),
        "reference": str(clone if clone.exists() else clone_default) if (clone.exists() or clone_default.exists()) else None,
    }


# ---------------- engines (each writes a WAV/MP3 file) ----------------

def _edge(text: str, out: Path, voice: dict) -> None:
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(text, voice["name"], rate=voice["rate"], pitch=voice["pitch"])
        await comm.save(str(out))

    # The free Edge endpoint drops connections intermittently; retry with backoff.
    import time
    for attempt in range(6):
        try:
            asyncio.run(go())
            return
        except Exception as e:  # noqa: BLE001
            if attempt == 5:
                raise
            log(f"edge-tts lỗi lần {attempt + 1} ({type(e).__name__}); thử lại.")
            time.sleep(2 * (attempt + 1))


def _elevenlabs(text: str, out: Path, voice: dict) -> None:
    s = load_settings()["voice"]
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice['elevenlabs']}",
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "accept": "audio/mpeg"},
        json={"text": text, "model_id": s.get("elevenlabs_model", "eleven_multilingual_v2")},
        timeout=300,
    )
    r.raise_for_status()
    out.write_bytes(r.content)


def _chunks(text: str, max_bytes: int = 4000) -> list[str]:
    parts = re.split(r"(?<=[.!?。！？])\s*", text)
    out, cur = [], ""
    for p in parts:
        if len((cur + p).encode("utf-8")) > max_bytes and cur:
            out.append(cur)
            cur = ""
        cur += p + ("" if p.endswith(("。", "！", "？")) else " ")
    return out + [cur] if cur.strip() else out


def _google(text: str, out: Path, voice: dict) -> None:
    """Google Cloud Text-to-Speech (Chirp 3 HD voices: vi-VN, en-US, ja-JP)."""
    import base64
    key = os.environ["GOOGLE_TTS_API_KEY"]
    name = voice["google"]
    lang = "-".join(name.split("-")[:2])
    pieces = []
    for i, chunk in enumerate(_chunks(text)):  # API limit: 5000 bytes per request
        r = requests.post(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={key}", timeout=120,
                          json={"input": {"text": chunk}, "voice": {"languageCode": lang, "name": name},
                                "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 48000}})
        r.raise_for_status()
        piece = out.with_name(f"{out.stem}_g{i}.wav")
        piece.write_bytes(base64.b64decode(r.json()["audioContent"]))
        pieces.append(piece)
    _join(pieces, out)


_VIENEU = {}


def _vieneu(text: str, out: Path, voice: dict) -> None:
    """VieNeu-TTS (local, Apache-2.0): Vietnamese + English, voice cloning from a 3-8 s clip."""
    from vieneu import Vieneu
    tts = _VIENEU.get("tts") or _VIENEU.setdefault("tts", Vieneu())
    if voice.get("reference"):
        key = "ref:" + voice["reference"]
        ref = _VIENEU.get(key) or _VIENEU.setdefault(key, tts.encode_reference(voice["reference"]))
    else:  # no clone sample: give each channel a different preset voice
        presets = tts.list_preset_voices()
        ref = tts.get_preset_voice(presets[voice["channel_index"] % len(presets)][1])
    audio = tts.infer(text=text, voice=ref)
    tts.save(audio, str(out))


_KOKORO = {}


def _kokoro(text: str, out: Path, voice: dict) -> None:
    """Kokoro-82M (local, Apache-2.0): best for American English (af_heart)."""
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    lang = voice["kokoro_lang"]
    pipe = _KOKORO.get(lang) or _KOKORO.setdefault(lang, KPipeline(lang_code=lang))
    audio = [a for _, _, a in pipe(text, voice=voice["kokoro"])]
    sf.write(str(out), np.concatenate(audio), 24000)


ENGINES = {"edge": _edge, "elevenlabs": _elevenlabs, "google": _google, "vieneu": _vieneu, "kokoro": _kokoro}


def _join(pieces: list[Path], out: Path) -> None:
    if len(pieces) == 1:
        pieces[0].replace(out)
        return
    inputs = sum((["-i", str(p)] for p in pieces), [])
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex",
         f"concat=n={len(pieces)}:v=0:a=1", str(out)])
    for p in pieces:
        p.unlink(missing_ok=True)


def synthesize(text: str, out: Path, voice: dict) -> float:
    """Render `text` to `out` with the market's engine; falls back to edge-tts if that engine fails."""
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_name(out.stem + "_raw" + (".mp3" if voice["engine"] in ("edge", "elevenlabs") else ".wav"))
    try:
        ENGINES[voice["engine"]](text, raw, voice)
    except Exception as e:  # noqa: BLE001 — keep the line moving, log the reason
        if voice["engine"] == "edge":
            raise
        log(f"Giọng {voice['engine']} lỗi ({e}); dùng tạm edge-tts.")
        raw = out.with_name(out.stem + "_raw.mp3")
        _edge(text, raw, voice)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", "48000", "-ac", "1", str(out)])
    raw.unlink(missing_ok=True)
    return media_duration(out)


def synthesize_cached(text: str, out: Path, voice: dict) -> float:
    """Same as synthesize(), but reuses an earlier take of the exact same text + voice (data/cache/voice)."""
    import hashlib
    import shutil
    from .common import path_of
    key = "|".join([voice["engine"], voice.get("name") or "", voice.get("reference") or "",
                    str(voice.get("channel_index")), voice.get("rate", ""), text])
    cache = path_of("cache") / "voice" / (hashlib.sha1(key.encode("utf-8")).hexdigest()[:20] + ".wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists() and cache.stat().st_size > 1000:
        shutil.copy(cache, out)
        return media_duration(out)
    dur = synthesize(text, out, voice)
    cache.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(out, cache)
    return dur


# ---------------- subtitles ----------------

def split_sentences(text: str, market_id: str, max_len: int) -> list[str]:
    if market_id == "ja":
        parts = re.split(r"(?<=[。！？])", text)
    else:
        parts = re.split(r"(?<=[.!?…])\s+", text)
    lines = []
    for p in (x.strip() for x in parts):
        if not p:
            continue
        while len(p) > max_len:  # break long sentences at a comma/space near max_len
            cut = max(p.rfind(c, 0, max_len) for c in (",", "、", " ", "，"))
            cut = cut if cut > max_len // 3 else max_len
            lines.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            lines.append(p)
    return lines


def timed_lines(text: str, start: float, duration: float, market_id: str, max_len: int) -> list[tuple]:
    """Distribute segment duration over its sentences by character length."""
    lines = split_sentences(text, market_id, max_len)
    total = sum(len(l) for l in lines) or 1
    t, out = start, []
    for l in lines:
        d = duration * len(l) / total
        out.append((t, t + d, l))
        t += d
    return out


def _ts(sec: float) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")


def write_srt(entries: list[tuple], path: Path) -> None:
    rows = [f"{i}\n{_ts(a)} --> {_ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(entries, 1)]
    path.write_text("\n".join(rows), encoding="utf-8")
