"""Second-language audio track for the SAME picture (YouTube multi-language audio).

The picture is cut on the main-language (EN) timeline. For the second language (VI), every beat is voiced and
fitted into the EN beat's slot: sped up (max 1.25×) when longer, slowed (min 0.85×) when shorter, so it fills ~93% of the scene.
Then the same music and SFX recipe is mixed in, so the track is exactly as long as the video.

Outputs next to the video:
  audio_<lang>.m4a              upload to YouTube as an extra audio track
  subtitles_<lang>.srt          subtitles timed on the same picture
  xem-thu_<lang>.mp4            the video with this track, to review on a phone
"""
from __future__ import annotations

import json
from pathlib import Path

from . import style_v2, voice as voice_mod
from . import du_an
from .common import ROOT, log, media_duration, run

MAX_TEMPO = 1.25
MIN_TEMPO = 0.85


def _srt_time(t: float) -> str:
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"


def build_track(video: Path, timeline_json: Path, beats_text: list[str], v: dict, lang: str, workdir: Path) -> dict:
    tl = json.loads(timeline_json.read_text(encoding="utf-8"))["beats"]
    if len(tl) != len(beats_text):
        raise ValueError(f"Số beat không khớp: hình {len(tl)} / lời {len(beats_text)}")
    mix = json.loads(video.with_name(video.stem + "_mix.json").read_text(encoding="utf-8"))
    total = float(mix["total"])
    workdir.mkdir(parents=True, exist_ok=True)
    pieces, srt, fast, overflow = [], [], 0, []
    for i, (b, text) in enumerate(zip(tl, beats_text)):
        start = float(b["start"])
        end = float(tl[i + 1]["start"]) if i + 1 < len(tl) else float(mix["speech"])
        slot = max(0.3, end - start)
        spoken = text
        if lang == "vi":
            from .vi_numbers import speak
            spoken = speak(text)
        raw = workdir / f"r{i:03d}.wav"
        dur = voice_mod.synthesize_cached(spoken, raw, v)
        # anh 17/12: VI read ~1.5 s shorter than EN per scene, then sat silent while the EN text cues kept coming,
        # so it felt out of sync. Fit every line to ~93% of its scene: slow short lines (down to 0.85×) as well as
        # speeding up long ones (up to 1.25×).
        tempo = max(MIN_TEMPO, min(MAX_TEMPO, dur / (slot * 0.93)))
        if abs(tempo - 1.0) < 0.02:
            tempo = 1.0
        if tempo > 1.0:
            fast += 1
        if dur / tempo > slot + 0.05:
            overflow.append(i + 1)
        said = dur / tempo
        out = workdir / f"p{i:03d}.wav"
        af = (f"atempo={tempo:.4f}," if abs(tempo - 1.0) > 0.001 else "") + f"apad=whole_dur={slot:.3f},atrim=0:{slot:.3f}"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af, "-ar", "48000", "-ac", "2", str(out)])
        pieces.append(out)
        srt.append((start, start + min(said, slot), text))
    # one voice file on the picture timeline
    lst = workdir / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in pieces), encoding="utf-8")
    voice_wav = workdir / "voice.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(voice_wav)])

    # same music + SFX recipe as the main track
    inputs = ["-i", str(voice_wav)]
    from .assemble import music_on
    if mix.get("music") and not music_on():
        log(f"Nhạc nền đang tắt: bản {lang} chỉ có giọng + sfx")
        mix["music"] = ""
    if mix.get("music") and not Path(mix["music"]).exists():
        log(f"Bài nhạc {mix['music']} không còn (đã bị cấm hoặc chuyển): bản {lang} dựng không nhạc nền")
        mix["music"] = ""
    beds = [b for b in mix.get("beds") or [] if Path(b["path"]).exists()]
    if len(beds) != len(mix.get("beds") or []):
        log(f"Thiếu {len(mix.get('beds') or []) - len(beds)} tệp nền âm: bản {lang} bỏ phần đó")
    from . import kho_sfx
    li, lp, labels, keys = kho_sfx.layers(mix.get("music") or None, float(mix.get("music_at") or 0), beds,
                                          mix.get("cues", []), mix.get("cue_files") or None, total, 1)
    head, sink = kho_sfx.voice_split("[0:a]", f"aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total:.3f}",
                                     keys)
    inputs += li
    parts = [head] + sink + lp
    mix_in = ["[vo]"] + labels
    parts.append(f"{''.join(mix_in)}amix=inputs={len(mix_in)}:duration=first:normalize=0,"
                 f"{du_an.loudnorm()},aresample=48000[a]")
    track = video.with_name(f"audio_{lang}.m4a")
    from .common import run_to
    run_to(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(parts), "-map", "[a]", "-c:a", "aac",
            "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{total:.3f}"], track)
    srt_path = video.with_name(f"subtitles_{lang}.srt")
    srt_path.write_text("\n".join(f"{n}\n{_srt_time(a)} --> {_srt_time(b)}\n{t}\n" for n, (a, b, t) in enumerate(srt, 1)),
                        encoding="utf-8")
    preview = video.with_name(f"xem-thu_{lang}.mp4")
    run_to(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(track), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
            "-c:a", "copy", "-shortest", "-movflags", "+faststart"], preview)
    vlen, alen = media_duration(video), media_duration(track)
    log(f"Bản âm thanh {lang}: {alen:.2f}s (hình {vlen:.2f}s), {fast} câu đọc nhanh hơn, tràn ở câu {overflow or 'không'}")
    return {"track": str(track), "srt": str(srt_path), "preview": str(preview), "video_seconds": vlen,
            "audio_seconds": alen, "sped_up": fast, "overflow": overflow}
