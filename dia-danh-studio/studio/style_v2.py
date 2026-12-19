"""Style v2: animated text (ASS/libass), punchy pacing, music with ducking, SFX, warm grade.

Turned on per script (`"style": "v2"`) or globally (`video.style: v2` in settings.yaml).
A beat may carry:
  fx:   [{type: count|title|kicker|strike|chapter|label|quote|flash, at: 0..1 of the beat's speech, ...}]
  sfx:  "boom" | "whoosh"   (played at the beat start)
  tts:  spoken text (default: display text with numbers read out by vi_numbers)
  speed: voice tempo for this beat (e.g. 1.08)
  min_shots: at least this many cuts inside the beat
  music_in: music starts at this beat (default: first beat)
Text in [brackets] inside fx text is highlighted yellow.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from . import du_an
from .common import ROOT, load_settings, log, media_duration, run

YELLOW = "&H003DC8FF&"   # #FFC83D in ASS BGR
WHITE = "&H00FFFFFF&"
RED = "&H003C3CE8&"
BLACK = "&H00000000&"
F_BLACK = "Be Vietnam Pro Black"
F_XB = "Be Vietnam Pro ExtraBold"
F_BOLD = "Be Vietnam Pro"
FONT_FILES = ["BeVietnamPro-Black.ttf", "BeVietnamPro-ExtraBold.ttf", "BeVietnamPro-Bold.ttf"]
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/bevietnampro/"
SHOT_SECONDS = 2.6       # target cut length in v2 (spec: 1.5–3.5 s)
END_SECONDS = 6.0        # end screen (frozen last frame + music) for YouTube end-screen elements


def enabled(script: dict | None = None) -> bool:
    if script and script.get("style"):
        return script["style"] == "v2"
    return load_settings()["video"].get("style") == "v2"


# ----------------------------------------------------------------------------- assets

def ensure_assets() -> None:
    import requests
    fdir = ROOT / "assets" / "fonts"
    fdir.mkdir(parents=True, exist_ok=True)
    for f in FONT_FILES:
        p = fdir / f
        if not p.exists():
            r = requests.get(FONT_URL + f, timeout=60)
            r.raise_for_status()
            p.write_bytes(r.content)
    sdir = ROOT / "assets" / "sfx"
    sdir.mkdir(parents=True, exist_ok=True)
    boom, whoosh = sdir / "boom.wav", sdir / "whoosh.wav"
    if not boom.exists():
        # low sine 50 Hz + a little sub noise, fast attack, 1.2 s exponential decay
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=50:duration=1.4:sample_rate=48000",
             "-f", "lavfi", "-i", "anoisesrc=d=1.4:c=brown:a=0.3:r=48000",
             "-filter_complex",
             "[1:a]lowpass=f=120[n];[0:a][n]amix=inputs=2:weights=1 0.5:normalize=0,"
             "volume='exp(-3.2*t)':eval=frame,afade=t=in:d=0.005,volume=2.2,aformat=channel_layouts=stereo",
             str(boom)])
    if not whoosh.exists():
        # white noise through a band-pass that sweeps up, 0.45 s, fade in/out
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=0.45:c=pink:r=48000:a=0.6",
             "-af", "highpass=f=300,lowpass=f=6000,afade=t=in:d=0.25,afade=t=out:st=0.25:d=0.2,"
                    "volume=1.4,aformat=channel_layouts=stereo",
             str(whoosh)])


# ----------------------------------------------------------------------------- ASS helpers

def _t(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _hl(text: str, base: str = WHITE) -> str:
    """[word] → yellow."""
    return re.sub(r"\[([^\]]+)\]", lambda m: f"{{\\c{YELLOW}}}{m.group(1)}{{\\c{base}}}", text)


NUM = {"thousands": ".", "decimal": ","}   # Vietnamese default; English: set_market("en")


def set_market(market_id: str) -> None:
    NUM.update({"thousands": ",", "decimal": "."} if market_id == "en" else {"thousands": ".", "decimal": ","})


def _fmt_num(n: float, decimals: int = 0) -> str:
    if decimals:
        return f"{n:.{decimals}f}".replace(".", NUM["decimal"])
    return f"{int(round(n)):,}".replace(",", NUM["thousands"])


POP = "\\fscx70\\fscy70\\t(0,170,\\fscx108\\fscy108)\\t(170,270,\\fscx100\\fscy100)"


class Ass:
    def __init__(self, W: int, H: int):
        self.W, self.H = W, H
        self.ev: list[str] = []
        self.k = W / 1920

    def px(self, v: float) -> int:
        return int(round(v * self.k))

    def header(self) -> str:
        p = self.px
        portrait = self.H > self.W
        sub_size = p(58) if not portrait else int(58 * self.W / 1080 * 1.05)
        sub_mv = p(70) if not portrait else int(self.H * 0.26)
        return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {self.W}
PlayResY: {self.H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{F_BOLD},{sub_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,{p(4) if not portrait else 4},{p(2) if not portrait else 2},2,{p(220)},{p(220)},{sub_mv},1
Style: Title,{F_BLACK},{p(165)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,{p(5)},{p(4)},5,{p(80)},{p(80)},0,1
Style: Count,{F_BLACK},{p(250)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,{p(6)},{p(5)},5,0,0,0,1
Style: Unit,{F_XB},{p(72)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,{p(6)},0,1,{p(4)},{p(3)},5,0,0,0,1
Style: Kicker,{F_XB},{p(40)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,{p(5)},0,1,{p(3)},{p(2)},7,0,0,0,1
Style: Label,{F_XB},{p(36)},&H00FFFFFF,&H00FFFFFF,{RED},{RED},0,0,0,0,100,100,{p(3)},0,3,{p(14)},0,9,0,{p(70)},{p(70)},1
Style: ChapNum,{F_BLACK},{p(420)},{YELLOW},&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,{p(6)},{p(6)},4,0,0,0,1
Style: ChapText,{F_XB},{p(84)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,{p(3)},0,1,{p(4)},{p(3)},4,0,0,0,1
Style: Shape,{F_BOLD},20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def add(self, layer: int, a: float, b: float, style: str, text: str) -> None:
        if b - a < 0.02:
            return
        self.ev.append(f"Dialogue: {layer},{_t(a)},{_t(b)},{style},,0,0,0,,{text}")

    # ---- primitives
    def band(self, a: float, b: float, y: int, h: int) -> None:
        """Soft dark gradient band behind big text (does not blur the picture)."""
        W = self.W
        self.add(1, a, b, "Shape",
                 f"{{\\pos(0,{y - h // 2})\\c{BLACK}\\alpha&H70&\\bord0\\shad0\\blur{self.px(60)}\\fad(120,150)"
                 f"\\p1}}m 0 0 l {W} 0 l {W} {h} l 0 {h}{{\\p0}}")

    def flash(self, a: float) -> None:
        W, H = self.W, self.H
        self.add(9, a, a + 0.12, "Shape",
                 f"{{\\pos(0,0)\\c{WHITE}\\alpha&H4D&\\bord0\\shad0\\t(30,110,\\alpha&HFF&)"
                 f"\\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}{{\\p0}}")

    def title(self, a: float, b: float, text: str, size: str = "l") -> None:
        scale = {"xl": 1.25, "l": 1.0, "m": 0.72, "s": 0.5}.get(size, 1.0)
        fs = self.px(165 * scale) if self.W >= self.H else int(165 * scale * self.W / 1080 * 0.62)
        cy = self.H // 2 if self.W >= self.H else int(self.H * 0.40)
        self.band(a, b, cy, int(fs * 2.1))
        self.add(5, a, b, "Title", f"{{\\pos({self.W // 2},{cy})\\fs{fs}{POP}\\fad(0,160)}}{_hl(text)}")
        self.flash(a)

    def count(self, a: float, b: float, to: float, suffix: str = "", prefix: str = "") -> None:
        fs = self.px(250) if self.W >= self.H else int(250 * self.W / 1080 * 0.7)
        cy = self.H // 2 - self.px(40) if self.W >= self.H else int(self.H * 0.38)
        self.band(a, b, cy + self.px(40), int(fs * 2.0))
        decimals = 0 if float(to).is_integer() else 1
        steps, step = 12, 2 / 30   # 0.8 s, one event every 2 frames
        for i in range(steps):
            x = (i + 1) / steps
            v = to * (1 - (1 - x) ** 3)
            t0 = a + i * step
            t1 = a + (i + 1) * step if i < steps - 1 else b
            pop = POP if i == steps - 1 else ""
            fade = "\\fad(0,160)" if i == steps - 1 else ""
            self.add(5, t0, t1, "Count", f"{{\\pos({self.W // 2},{cy})\\fs{fs}{pop}{fade}}}"
                                         f"{prefix}{{\\c{YELLOW}}}{_fmt_num(v, decimals)}")
        if suffix:
            self.add(5, a + 0.15, b, "Unit",
                     f"{{\\pos({self.W // 2},{cy + int(fs * 0.62)})\\fs{int(fs * 0.29)}\\fad(150,160)}}{_hl(suffix)}")

    def kicker(self, a: float, b: float, text: str) -> None:
        x, y = (self.px(120), self.px(130)) if self.W >= self.H else (60, int(self.H * 0.12))
        fs = self.px(40) if self.W >= self.H else 44
        bar_h = int(fs * 1.25)
        self.add(6, a, b, "Shape",
                 f"{{\\move({x - self.px(400)},{y},{x - self.px(28)},{y},0,270)\\c{YELLOW}\\bord0\\shad0\\fad(0,160)"
                 f"\\p1}}m 0 0 l {self.px(10)} 0 l {self.px(10)} {bar_h} l 0 {bar_h}{{\\p0}}")
        self.add(6, a, b, "Kicker",
                 f"{{\\move({x - self.px(400)},{y},{x},{y},0,270)\\fs{fs}\\fad(0,160)}}{_hl(text.upper())}")

    def strike(self, a: float, b: float, text: str) -> None:
        fs = self.px(150) if self.W >= self.H else int(150 * self.W / 1080 * 0.6)
        cy = self.H // 2 if self.W >= self.H else int(self.H * 0.40)
        self.band(a, b, cy, int(fs * 2))
        self.add(5, a, b, "Title", f"{{\\pos({self.W // 2},{cy})\\fs{fs}{POP}\\fad(0,160)}}{text}")
        w = int(len(text) * fs * 0.62) + self.px(40)
        x0 = self.W // 2 - w // 2
        lh = max(6, int(fs * 0.09))
        d = 0.35
        self.add(6, a + d, b, "Shape",
                 f"{{\\pos({x0},{cy - lh // 2})\\c{RED}\\bord0\\shad0\\fad(0,160)"
                 f"\\clip(0,0,{x0},{self.H})\\t(0,200,\\clip(0,0,{x0 + w},{self.H}))"
                 f"\\p1}}m 0 0 l {w} 0 l {w} {lh} l 0 {lh}{{\\p0}}")

    def chapter(self, a: float, b: float, num: str, text: str) -> None:
        W, H = self.W, self.H
        self.add(1, a, b, "Shape",
                 f"{{\\pos(0,0)\\c{BLACK}\\alpha&H60&\\bord0\\shad0\\fad(100,200)"
                 f"\\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}{{\\p0}}")
        self.flash(a)
        if W >= H:
            self.add(7, a, b, "ChapNum", f"{{\\pos({self.px(150)},{H // 2})\\fad(0,200){POP}}}{num}")
            self.add(7, a + 0.12, b, "ChapText",
                     f"{{\\move({self.px(820)},{H // 2},{self.px(760)},{H // 2},0,300)\\fad(120,200)\\q0}}"
                     f"{_hl(text)}")
        else:
            self.add(7, a, b, "Title", f"{{\\pos({W // 2},{int(H * 0.36)})\\fs{int(W * 0.42)}\\c{YELLOW}{POP}"
                                       f"\\fad(0,200)}}{num}")
            self.add(7, a + 0.12, b, "Title", f"{{\\pos({W // 2},{int(H * 0.52)})\\fs{int(W * 0.075)}\\fad(120,200)}}"
                                              f"{_hl(text)}")

    def label(self, a: float, b: float, text: str) -> None:
        self.add(6, a, b, "Label", f"{{\\fad(150,200)}}{text}")

    def quote(self, a: float, b: float, text: str, by: str) -> None:
        fs = self.px(130) if self.W >= self.H else int(self.W * 0.085)
        cy = self.H // 2 - self.px(30) if self.W >= self.H else int(self.H * 0.40)
        self.band(a, b, cy + self.px(30), int(fs * 3))
        self.add(5, a, b, "Title", f"{{\\pos({self.W // 2},{cy})\\fs{fs}\\c{YELLOW}{POP}\\fad(0,200)}}“{text}”")
        self.add(5, a + 0.3, b, "Unit", f"{{\\pos({self.W // 2},{cy + int(fs * 0.95)})\\fs{int(fs * 0.42)}"
                                        f"\\fad(200,200)}}— {by}")
        self.flash(a)

    # ---- subtitles: 3–6 word chunks, keywords yellow
    def subs(self, a: float, speech: float, text: str, hide: list[tuple[float, float]]) -> None:
        words = text.split()
        if not words:
            return
        chunks, cur = [], []
        for w in words:
            cur.append(w)
            ends = w[-1] in ".?!,;:"
            if (len(cur) >= 3 and ends) or len(cur) >= 6 or len(" ".join(cur)) > 30:
                chunks.append(cur)
                cur = []
        if cur:
            if chunks and len(cur) < 3 and len(" ".join(chunks[-1] + cur)) <= 38:
                chunks[-1] += cur
            else:
                chunks.append(cur)
        total = sum(len(" ".join(c)) + 2 for c in chunks)
        t = a
        for i, c in enumerate(chunks):
            d = speech * (len(" ".join(c)) + 2) / total
            s, e = t, t + d
            t = e
            if any(s < hb and e > ha for ha, hb in hide):
                continue
            out = []
            for j, w in enumerate(c):
                core = w.strip(".,?!;:“”\"()")
                first = (i == 0 and j == 0) or (j == 0 and chunks[i - 1][-1][-1] in ".?!")
                key = bool(re.search(r"\d", core)) or (core[:1].isupper() and not first and len(core) > 1)
                out.append(f"{{\\c{YELLOW}\\fscx105\\fscy105}}{w}{{\\c{WHITE}\\fscx100\\fscy100}}" if key else w)
            self.add(3, s, e - 0.02, "Sub", "{\\fad(60,0)}" + " ".join(out))

    def write(self, path: Path) -> Path:
        path.write_text(self.header() + "\n".join(self.ev) + "\n", encoding="utf-8")
        return path


# ----------------------------------------------------------------------------- script → ASS

def build_ass(beats: list[dict], W: int, H: int, out: Path) -> dict:
    """beats: [{start, speech, end, beat}] from beats.build. Returns stats + sfx cue list."""
    ass = Ass(W, H)
    cues: list[tuple[float, str]] = []
    n_fx = 0
    for b in beats:
        beat, a0, sp, end = b["beat"], b["start"], b["speech"], b["end"]
        def _ok(f):  # auto-written scripts sometimes leave out a field: drop that effect, keep the build going
            t = f.get("type")
            need = {"count": ("to",), "chapter": ("num", "text"), "flash": ()}.get(t, ("text",))
            try:
                float(f.get("at", 0))
                if t == "count":
                    float(f["to"])
            except (TypeError, ValueError, KeyError):
                return False
            return bool(t) and all(f.get(k) not in (None, "") for k in need)
        fxs = sorted([f for f in beat.get("fx") or [] if _ok(f)], key=lambda f: float(f.get("at", 0)))
        hide = []
        for i, f in enumerate(fxs):
            a = a0 + sp * float(f.get("at", 0))
            nxt = a0 + sp * float(fxs[i + 1].get("at", 1)) if i + 1 < len(fxs) else None
            dur = f.get("dur") or {"chapter": 2.4, "kicker": 3.2, "label": 3.6, "flash": 0.12}.get(f["type"], 2.3)
            e = min(a + dur, end + 0.05)
            if nxt is not None and f["type"] in ("title", "count", "strike", "quote"):
                e = min(e, nxt - 0.03)
            typ = f["type"]
            if typ == "flash":
                ass.flash(a)
                cues.append((a, "whoosh"))
                continue
            n_fx += 1
            if typ == "title":
                ass.title(a, e, f["text"], f.get("size", "l"))
            elif typ == "count":
                ass.count(a, e, float(f["to"]), f.get("suffix", ""), f.get("prefix", ""))
            elif typ == "kicker":
                ass.kicker(a, e, f["text"])
            elif typ == "strike":
                ass.strike(a, e, f["text"])
            elif typ == "chapter":
                e = max(e, a + 2.2)
                ass.chapter(a, e, f["num"], f["text"])
                hide.append((a, e))
                cues.append((a, "whoosh"))
            elif typ == "label":
                ass.label(a, e, f["text"])
            elif typ == "quote":
                e = max(e, end + 0.05)
                ass.quote(a, e, f["text"], f.get("by", ""))
                hide.append((a, e))
        if beat.get("sfx"):
            cues.append((a0, beat["sfx"]))
        ass.subs(a0, sp, beat["text"], hide)
    ass.write(out)
    music_at = next((b["start"] + b["speech"] * 0.35 for b in beats if b["beat"].get("music_in")), 0.0)
    return {"text_cards": n_fx, "cues": sorted(cues), "music_at": music_at}


# ----------------------------------------------------------------------------- final mix

def mix(video: Path, voice: Path, music: Path | None, ass_path: Path, cues: list[tuple[float, str]],
        music_at: float, workdir: Path, out: Path, beds: list[dict] | None = None,
        cue_paths: list[str] | None = None) -> Path:
    vs = load_settings()["video"]
    speech = media_duration(voice)
    portrait = "short" in out.name
    end = 0.0 if portrait else END_SECONDS
    total = speech + end
    ensure_assets()
    fontsdir = workdir / "fonts"
    fontsdir.mkdir(exist_ok=True)
    for f in FONT_FILES:
        shutil.copy(ROOT / "assets" / "fonts" / f, fontsdir / f)
    if ass_path.resolve() != (workdir / "text.ass").resolve():
        shutil.copy(ass_path, workdir / "text.ass")

    inputs = ["-i", str(video), "-i", str(voice)]
    from . import kho_sfx
    li, lp, labels, keys = kho_sfx.layers(str(music) if music else None, music_at, beds or [], cues, cue_paths,
                                          total, 2)
    head, sink = kho_sfx.voice_split("[1:a]", f"aformat=sample_rates=48000:channel_layouts=stereo,apad=pad_dur={end + 0.1:.2f}",
                                     keys)
    inputs += li
    parts = [head] + sink + lp
    mix_in = ["[vo]"] + labels
    if not music and not beds:
        log("Không nhạc nền, không nền âm — video chỉ có giọng đọc và hiệu ứng.")
    parts.append(f"{''.join(mix_in)}amix=inputs={len(mix_in)}:duration=first:normalize=0,"
                 f"{du_an.loudnorm()},aresample=48000[a]")
    grade = ("eq=contrast=1.06:saturation=1.12:gamma=0.98,colorbalance=rs=0.04:gs=0.01:bs=-0.04:rm=0.03:bm=-0.03,"
             "vignette=PI/5,noise=alls=5:allf=t")
    pad = f"tpad=stop_mode=clone:stop_duration={end:.2f}," if end else ""
    vf = f"[0:v]{pad}{grade},ass=text.ass:fontsdir=fonts[v]"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", f"{vf};{';'.join(parts)}",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", vs["preset"], "-crf", str(vs["crf"]),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-t", f"{total:.3f}", "-movflags", "+faststart", (workdir / "final.mp4").resolve().as_posix()]
    from .assemble import _run_in
    _run_in(cmd, workdir)
    import shutil as _sh
    for _a in range(4):  # local render, then copy to the NAS (SMB writes of MP4 can fail at random)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            _sh.copyfile(workdir / "final.mp4", out)
            break
        except OSError:
            if _a == 3:
                raise
            import time as _tt
            _tt.sleep(3)
    (workdir / "final.mp4").unlink(missing_ok=True)
    # remember the audio recipe so a second language track can be mixed identically (same music, same SFX)
    import json as _json
    out.with_name(out.stem + "_mix.json").write_text(_json.dumps(
        {"music": str(music) if music else "", "music_at": music_at, "cues": cues, "end": end, "speech": speech,
         "beds": beds or [], "cue_files": cue_paths or [],
         "total": total}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def phone_copy(src: Path, out: Path, max_mb: int = 90, height: int = 720) -> Path:
    """H.264 copy for phones (720p by default), sized under max_mb."""
    dur = media_duration(src) or 1
    kbps = int(max_mb * 8 * 1024 / dur * 0.92) - 128
    from .common import run_to
    ab = 128 if max_mb > 30 else 64
    kbps = int(max_mb * 8 * 1024 / dur * 0.9) - ab
    if kbps < 300 and max_mb <= 20:
        # too long for one small file: cut into parts of ~5 minutes (each part < max_mb)
        n = int(dur // 300) + 1
        part = dur / n
        outs = []
        for i in range(n):
            o = out.with_name(f"{out.stem}-phan-{i + 1}-tren-{n}{out.suffix}")
            k = max(300, min(int(max_mb * 8 * 1024 / part * 0.9) - ab, 2500))
            run_to(["ffmpeg", "-y", "-v", "error", "-ss", f"{i * part:.2f}", "-t", f"{part:.2f}", "-i", str(src),
                    "-vf", f"scale=-2:{height}", "-c:v", "libx264", "-preset", "medium", "-b:v", f"{k}k",
                    "-maxrate", f"{int(k * 1.3)}k", "-bufsize", f"{k * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", f"{ab}k", "-ar", "48000", "-movflags", "+faststart"], o)
            outs.append(o)
        return outs[0]
    kbps = max(300, min(kbps, 2500))
    run_to(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", f"scale=-2:{height}", "-c:v", "libx264", "-preset", "medium",
            "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.3)}k", "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-c:a", "aac", "-b:a", f"{ab}k", "-ar", "48000", "-movflags", "+faststart"], out)
    return out
