"""Build the final video with ffmpeg: shot clusters (flycam/toàn → trung → cận) + voice + music + subtitles."""
from __future__ import annotations

import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import du_an
from .common import ROOT, load_settings, log, media_duration, pick_font, run

# Base on-screen time per shot type (seconds). Scaled to fit narration length.
SHOT_SECONDS = {"aerial": 6.0, "wide": 5.0, "beauty": 5.0, "medium": 4.0, "close": 3.2, "detail": 2.6}
MAX_STRETCH = 1.6
SEGMENT_GAP = 0.4  # breath between segments


def plan_shots(cluster: list[dict], duration: float) -> list[tuple[dict, float, int]]:
    """Return [(asset, seconds, pass_index)] filling `duration` in cluster order."""
    if not cluster:
        return []
    base = [SHOT_SECONDS.get(a["shot_type"], 4.0) for a in cluster]
    total = sum(base)
    if duration <= total * MAX_STRETCH:
        scale = duration / total
        return [(a, b * scale, 0) for a, b in zip(cluster, base)]
    # Narration longer than one pass of the cluster: run the cluster again with other parts of each clip.
    out, t, p = [], 0.0, 0
    while t < duration - 0.05:
        for a, b in zip(cluster, base):
            d = min(b, duration - t)
            if d <= 0.05:
                break
            out.append((a, d, p))
            t += d
        p += 1
    return out


def render_shot(asset: dict, seconds: float, pass_idx: int, w: int, h: int, fps: int, out: Path,
                fade_in: bool) -> None:
    frames = max(1, round(seconds * fps))
    fade = ",fade=t=in:st=0:d=0.35" if fade_in else ""
    if asset["kind"] == "image":
        zw, zh = int(w * 1.2), int(h * 1.2)
        direction = pass_idx % 2  # alternate zoom in / zoom out
        z = "min(zoom+0.0009,1.18)" if direction == 0 else "if(eq(on,0),1.18,max(zoom-0.0009,1.0))"
        vf = (f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh},"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps},"
              f"setsar=1,format=yuv420p{fade}")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", asset["path"], "-vf", vf, "-frames:v", str(frames)]
    else:
        src_len = media_duration(Path(asset["path"])) or seconds
        start = min(1.0 + pass_idx * seconds, max(0.0, src_len - seconds - 0.2))
        loop = ["-stream_loop", "-1"] if src_len < seconds + 0.5 else []
        if loop:
            start = 0.0
        vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
              f"setsar=1,format=yuv420p{fade}")
        cmd = ["ffmpeg", "-y", "-v", "error", *loop, "-ss", f"{start:.2f}", "-i", asset["path"],
               "-t", f"{seconds:.3f}", "-vf", vf, "-frames:v", str(frames), "-an"]
    s = load_settings()["video"]
    run(cmd + ["-c:v", "libx264", "-preset", s["preset"], "-crf", str(s["crf"]), str(out)])


def title_card(text: str, w: int, h: int, fps: int, seconds: float, out: Path, font: str | None) -> None:
    """Fallback when no footage was found: dark card with the segment heading."""
    img = Image.new("RGB", (w, h), (12, 14, 20))
    draw = ImageDraw.Draw(img)
    f = ImageFont.truetype(font, size=int(h * 0.06)) if font else ImageFont.load_default()
    tw = draw.textlength(text, font=f)
    draw.text(((w - tw) / 2, h * 0.45), text, font=f, fill=(240, 240, 240))
    png = out.with_suffix(".png")
    img.save(png)
    frames = max(1, round(seconds * fps))
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(png), "-frames:v", str(frames),
         "-vf", f"fps={fps},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", str(out)])


def _concat(files: list[Path], out: Path, workdir: Path, copy: bool = True) -> None:
    lst = workdir / f"{out.stem}_list.txt"
    lst.write_text("".join(f"file '{f.resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    codec = ["-c", "copy"] if copy else []
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), *codec, str(out)])


def music_on() -> bool:
    """anh 18/12: background music off by default; voice + SFX only (no Content ID claims on any audio track)."""
    return bool(load_settings().get("video", {}).get("nhac_nen", False))


def pick_music(mood: str) -> Path | None:
    """Only tracks that pass the music licence gate (studio/kiem_nhac.py); none → no music, never an unsafe track."""
    from . import kiem_nhac
    if not music_on():
        log("Nhạc nền đang tắt (settings video.nhac_nen: false): chỉ dùng sfx")
        return None
    base = ROOT / load_settings()["paths"]["music"]
    if not base.exists():  # NAS down: use the local licensed stash (assets/music, credits in GHI-CONG-NHAC.txt)
        base = ROOT / "assets" / "music"
    safe = kiem_nhac.safe_tracks(base) if base.exists() else []
    same_mood = [p for p in safe if p.parent.name == mood]
    if same_mood or safe:
        return random.choice(same_mood or safe)
    log(f"Không có bài nhạc nào qua kiểm bản quyền trong {base}: dựng không nhạc nền")
    return None


def build(parts: list[dict], clusters: list[list[dict]], orientation: str, music_mood: str,
          srt: Path | None, workdir: Path, out: Path, font_script: str = "latin") -> Path:
    """parts: [{'audio': Path, 'duration': float, 'heading': str}] aligned with clusters."""
    settings = load_settings()
    vs = settings["video"]
    size = vs["long"] if orientation == "landscape" else vs["short"]
    w, h, fps = size["width"], size["height"], vs["fps"]
    font = pick_font(settings, font_script)
    workdir.mkdir(parents=True, exist_ok=True)

    seg_videos, seg_audios = [], []
    last_cluster: list[dict] = []
    for i, (part, cluster) in enumerate(zip(parts, clusters)):
        seg_len = part["duration"] + SEGMENT_GAP
        cluster = cluster or last_cluster
        shots = plan_shots(cluster, seg_len)
        files = []
        for j, (asset, secs, p) in enumerate(shots):
            f = workdir / f"s{i:02d}_{j:02d}.mp4"
            render_shot(asset, secs, p, w, h, fps, f, fade_in=(j == 0))
            files.append(f)
        if not files:
            f = workdir / f"s{i:02d}_card.mp4"
            title_card(part.get("heading", ""), w, h, fps, seg_len, f, font)
            files = [f]
        seg_v = workdir / f"seg{i:02d}.mp4"
        _concat(files, seg_v, workdir)
        seg_videos.append(seg_v)
        # pad narration with a short breath
        seg_a = workdir / f"seg{i:02d}.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(part["audio"]), "-af", f"apad=pad_dur={SEGMENT_GAP}",
             "-ar", "48000", "-ac", "2", str(seg_a)])
        seg_audios.append(seg_a)
        last_cluster = cluster
        log(f"Đoạn {i + 1}/{len(parts)}: {len(files)} cảnh, {seg_len:.1f}s")

    video = workdir / "video_only.mp4"
    _concat(seg_videos, video, workdir)
    voice = workdir / "voice.wav"
    _concat(seg_audios, voice, workdir, copy=False)
    return mix_final(video, voice, music_mood, srt, workdir, out, orientation, font)


def mix_final(video: Path, voice: Path, music_mood: str, srt: Path | None, workdir: Path, out: Path,
              orientation: str, font: str | None) -> Path:
    """Voice + optional music + burned subtitles → final mp4 (AAC 48 kHz, -14 LUFS)."""
    vs = load_settings()["video"]
    total = media_duration(voice)

    # Mix: voice + optional music (looped, quiet, fade out) → loudness -14 LUFS (YouTube reference)
    inputs = ["-i", str(video), "-i", str(voice)]
    music = pick_music(music_mood)
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        af = (f"[2:a]volume={vs['music_volume']},afade=t=out:st={max(0, total - 3):.2f}:d=3[m];"
              f"[1:a][m]amix=inputs=2:duration=first:normalize=0,{du_an.loudnorm()},aresample=48000[a]")
    else:
        log("Chưa có nhạc nền trong assets/music — video chỉ có giọng đọc.")
        af = f"[1:a]{du_an.loudnorm()},aresample=48000[a]"

    vf = "[0:v]null[v]"
    if srt and vs.get("subtitles", True):
        # libass needs plain relative paths → copy srt + font next to each other, run with cwd=workdir
        shutil.copy(srt, workdir / "subs.srt")
        fontsdir = workdir / "fonts"
        fontsdir.mkdir(exist_ok=True)
        style = "Fontsize=15,Outline=2,Shadow=0,MarginV=40" if orientation == "landscape" \
            else "Fontsize=13,Outline=2,Shadow=0,MarginV=70,Alignment=2"
        if font:
            shutil.copy(font, fontsdir / Path(font).name)
            family = ImageFont.truetype(font, 20).getname()[0]
            style = f"FontName={family},Bold=1," + style
        vf = f"[0:v]subtitles=subs.srt:fontsdir=fonts:force_style='{style}'[v]"

    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", f"{vf};{af}",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", vs["preset"], "-crf", str(vs["crf"]),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{total:.3f}",
           "-movflags", "+faststart", out.resolve().as_posix()]
    _run_in(cmd, workdir)
    return out


def _run_in(cmd: list[str], cwd: Path) -> None:
    import subprocess
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg lỗi khi ghép bản cuối:\n" + "\n".join(proc.stderr.splitlines()[-15:]))


# ---------------- thumbnail ----------------

def thumbnail(asset: dict | None, text: str, style: dict, out: Path, font_script: str = "latin") -> Path:
    settings = load_settings()
    W, H = 1280, 720
    if asset and asset["kind"] == "video":
        frame = out.with_suffix(".frame.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", "2", "-i", asset["path"], "-frames:v", "1", str(frame)])
        img = Image.open(frame).convert("RGB")
    elif asset:
        img = Image.open(asset["path"]).convert("RGB")
    else:
        img = Image.new("RGB", (W, H), (20, 20, 30))
    # cover-crop to 16:9
    scale = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1))
    left, top = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((left, top, left + W, top + H))

    font_path = pick_font(settings, font_script)
    draw = ImageDraw.Draw(img, "RGBA")
    size = 110
    font = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default()
    words = text.upper() if font_script == "latin" else text
    # shrink until it fits in 2 lines
    def wrap(f):
        if font_script == "cjk":
            per = max(1, int((W * 0.86) // f.size))
            return [words[i:i + per] for i in range(0, len(words), per)]
        lines, cur = [], ""
        for wd in words.split():
            test = (cur + " " + wd).strip()
            if draw.textlength(test, font=f) <= W * 0.86:
                cur = test
            else:
                lines.append(cur)
                cur = wd
        return lines + [cur] if cur else lines
    lines = wrap(font)
    while font_path and (len(lines) > 2 or any(draw.textlength(l, font=font) > W * 0.9 for l in lines)) and size > 50:
        size -= 8
        font = ImageFont.truetype(font_path, size)
        lines = wrap(font)
    box = style.get("box_color", "#000000CC")
    rgba = tuple(int(box[i:i + 2], 16) for i in (1, 3, 5)) + (int(box[7:9], 16) if len(box) > 7 else 200,)
    line_h = int(size * 1.35)
    y = H - len(lines) * (line_h + 14) - 40
    for l in lines:
        x0, y0, x1, y1 = draw.textbbox((60, y), l, font=font)   # real bounds incl. accents
        draw.rectangle([x0 - 20, y0 - 14, x1 + 20, y1 + 14], fill=rgba)
        draw.text((60, y), l, font=font, fill=style.get("text_color", "#FFFFFF"))
        y += line_h + 14
    img.save(out, quality=92)
    return out
