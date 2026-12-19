"""Beat-synced edit.

A script segment may carry `beats`: [{text, shot_type, query, source, overlay, match?, cluster?}].
Every beat (1-2 sentences) gets its own voice take, so its pictures last exactly as long as its words.
Inside a beat the pictures are a small CLUSTER of 2-4 shots of the SAME subject, changing shot size
(wide → medium → close …) so that two neighbouring shots never share an angle ("đá góc").
If no asset names the beat's subject, the beat becomes a text card on a blurred Giza-type background:
an unrelated picture is never used.
"""
from __future__ import annotations

import math
import os
import threading
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import footage, voice as voice_mod
from .assemble import _concat, mix_final
from .common import load_settings, log, media_duration, run, write_json
from . import style_v2

_PLATE_LOCK = threading.Lock()
KB = {"amount": 0.07, "ease": False}  # Ken Burns strength; v2 sets 0.10 with easing

BEAT_GAP = 0.15        # breath between beats
SEG_GAP = 0.4          # breath between segments
OVERLAY_SECONDS = 3.5  # lower-third / big number stays this long at the start of its beat
# Shot size → zoom applied to a still (Ken Burns) or a clip (crop). Different sizes = different angle.
ZOOM_STILL = {"aerial": 1.04, "wide": 1.04, "beauty": 1.04, "medium": 1.35, "close": 1.8, "detail": 2.1}
ZOOM_CLIP = {"aerial": 1.0, "wide": 1.0, "beauty": 1.0, "medium": 1.25, "close": 1.5, "detail": 1.65}
WEIGHT = {"aerial": 1.3, "wide": 1.2, "beauty": 1.2, "medium": 1.0, "close": 0.9, "detail": 0.85, "card": 1.0}
ALTERNATE = {"wide": "close", "aerial": "close", "beauty": "close", "medium": "wide", "close": "wide",
             "detail": "wide"}


# ----------------------------------------------------------------------------- script helpers

def has_beats(seg: dict) -> bool:
    return bool(seg.get("beats"))


def narration_of(seg: dict) -> str:
    return " ".join(b["text"].strip() for b in seg["beats"]) if has_beats(seg) else seg["narration"]


def shot_count(seconds: float) -> int:
    if seconds < 3.2:
        return 1
    return max(2, min(6, math.ceil(seconds / 3.7)))


def angle_order(primary: str, n: int, opening: bool) -> list[str]:
    """Shot sizes of one cluster: open wide/aerial, then move in. Neighbours always differ."""
    primary = primary if primary in ZOOM_STILL else "wide"
    if n <= 1:
        return ["wide" if opening and primary in ("medium", "close", "detail") else primary]
    first = primary if primary in ("aerial", "beauty") else "wide"
    if n == 2:
        return [first, primary if primary in ("medium", "close", "detail") else "close"]
    seq = [first, "medium", "close", "detail", "medium", "close"]
    if primary == "detail":
        seq[2], seq[3] = "detail", "close"
    return seq[:n]


def split_frames(total: int, angles: list[str]) -> list[int]:
    w = [WEIGHT.get(a, 1.0) for a in angles]
    s = sum(w)
    out, acc, done = [], 0.0, 0
    for x in w:
        acc += total * x / s
        f = round(acc) - done
        out.append(f)
        done += f
    return out


# ----------------------------------------------------------------------------- footage per beat

MAX_BEATS = int(os.environ.get("MAX_BEATS_PER_ASSET", "3"))  # beats one source file may cover
RECENT_BEATS = 2  # a file is not reused in the next 2 beats


class AssetPool:
    """Finds, filters and downloads assets for beats; tracks reuse so clips are cut from new places."""

    def __init__(self, flt: dict):
        self.flt = flt
        self.uses: dict[str, int] = {}
        self.ready: dict[str, dict] = {}
        # anti-repeat: one source file may carry at most MAX_BEATS beats per video and never the beats right after it
        self.beat_uses: dict[str, int] = {}
        self.recent: list[set[str]] = []

    def _get(self, cand: dict) -> dict | None:
        if cand["id"] in self.ready:
            return self.ready[cand["id"]]
        a = footage.download_asset(cand)
        if a:
            self.ready[cand["id"]] = a
        return a

    def for_beat(self, beat: dict, want: int, avoid: str | None) -> list[dict]:
        items = beat.get("cluster") or [{}]
        items = [{"query": it.get("query") or beat.get("query", ""), "source": it.get("source") or beat.get("source", "any"),
                  "match": it.get("match") or beat.get("match"), "shot_type": it.get("shot_type"),
                  "exclude": (it.get("exclude") or []) + (beat.get("exclude") or []), "alt": it.get("alt")}
                 for it in items]
        for it in items:  # Openverse (Flickr etc.) as automatic backup for Wikimedia search queries
            q = it["query"] or ""
            if not it.get("alt") and it["source"] in ("wikimedia", "any") and not q.lower().startswith(("file:", "category:")):
                it["alt"] = [{"query": q, "source": "openverse", "match": it.get("match")}]
        per_item = [footage.beat_candidates(it, self.flt) for it in items if it["query"]]
        picked = self._pick(per_item, want, avoid, fresh=True)
        if len(picked) < want:
            # the beat's own views are used up: widen each view (whole kho topic, the query without its match words)
            wide = [footage.beat_candidates(w, self.flt) for w in (self._widen(it) for it in items if it["query"]) if w]
            picked += self._pick(wide, want - len(picked), avoid, fresh=True, skip={p["id"] for p in picked})
        if len(picked) < min(2, want):
            # still short: least-used of everything found, so one file never fills a whole beat alone
            picked += self._pick(per_item, min(2, want) - len(picked), avoid, fresh=False,
                                 skip={p["id"] for p in picked})
        if len(picked) > 1 and picked[0]["id"] == avoid:
            picked = picked[1:] + picked[:1]
        for a in picked:
            self.beat_uses[a["id"]] = self.beat_uses.get(a["id"], 0) + 1
        self.recent.append({a["id"] for a in picked})
        return picked

    def _fresh(self, c: dict) -> bool:
        if c.get("pinned"):  # a named Wikimedia file was chosen on purpose
            return self.beat_uses.get(c["id"], 0) < MAX_BEATS
        return (self.beat_uses.get(c["id"], 0) < MAX_BEATS
                and not any(c["id"] in r for r in self.recent[-RECENT_BEATS:]))

    @staticmethod
    def _widen(it: dict) -> dict | None:
        q = it["query"] or ""
        if it["source"] == "kho" and ":" in q:
            return {**it, "query": q.split(":", 1)[0], "match": [""], "alt": None}
        if it.get("match") and it["source"] not in ("kho",) and not q.lower().startswith(("file:", "category:")):
            return {**it, "match": None, "alt": None}
        return None

    def _pick(self, per_item: list[list[dict]], want: int, avoid: str | None, fresh: bool,
              skip: set[str] | None = None) -> list[dict]:
        skip = set(skip or ())
        picked: list[dict] = []
        # round-robin over the cluster items so each named view gets a turn, least-used first
        pools = [sorted((x for x in c if not fresh or self._fresh(x)),
                        key=lambda x: (self.beat_uses.get(x["id"], 0), self.uses.get(x["id"], 0), x["id"] == avoid))
                 for c in per_item]
        idx = [0] * len(pools)
        while len(picked) < want and any(i < len(p) for i, p in zip(idx, pools)):
            for k, pool in enumerate(pools):
                while idx[k] < len(pool):
                    cand = pool[idx[k]]
                    idx[k] += 1
                    if cand["id"] in skip:
                        continue
                    a = self._get(cand)
                    if a:
                        picked.append(a)
                        skip.add(cand["id"])
                        break
                if len(picked) >= want:
                    break
        return picked

    def use(self, asset: dict) -> int:
        n = self.uses.get(asset["id"], 0)
        self.uses[asset["id"]] = n + 1
        return n


# ----------------------------------------------------------------------------- stills: plates

def _font(size: int) -> ImageFont.FreeTypeFont:
    from .common import pick_font
    f = pick_font(load_settings(), "latin")
    return ImageFont.truetype(f, size) if f else ImageFont.load_default()


def _focal(img: Image.Image, zoom: float) -> tuple[float, float]:
    """Centre of the most detailed window (edge energy), pulled a little toward the middle."""
    small = img.convert("L").resize((48, 27) if img.width >= img.height else (27, 48))
    edges = small.filter(ImageFilter.FIND_EDGES)
    w, h = edges.size
    px = edges.load()
    ww, wh = max(1, int(w / zoom)), max(1, int(h / zoom))
    best, bx, by = -1.0, w / 2, h / 2
    for y0 in range(0, h - wh + 1):
        for x0 in range(0, w - ww + 1, 2):
            s = sum(px[x, y] for y in range(y0, y0 + wh, 2) for x in range(x0, x0 + ww, 2))
            cx, cy = x0 + ww / 2, y0 + wh / 2
            s *= 1 - 0.35 * (abs(cx / w - 0.5) + abs(cy / h - 0.5))
            if s > best:
                best, bx, by = s, cx, cy
    return bx / w, by / h


def plate(asset: dict, W: int, H: int, workdir: Path) -> dict:
    """Still → plate at 4/3 of output size (cover-crop, or fit on a blurred copy when the aspect is far off)."""
    key = f"plate_{asset['id']}_{W}x{H}"
    png = workdir / "plates" / f"{re.sub(r'[^A-Za-z0-9_-]', '_', key)}.png"
    meta_f = png.with_suffix(".json")
    if png.exists() and meta_f.exists():
        import json
        return json.loads(meta_f.read_text())
    png.parent.mkdir(parents=True, exist_ok=True)
    PW, PH = W * 4 // 3, H * 4 // 3
    img = Image.open(asset["path"]).convert("RGB")
    ar, at = img.width / img.height, PW / PH
    loss = 1 - min(ar / at, at / ar)
    small = img.width < W * 0.55 and img.height < H * 0.55
    if loss <= 0.32 and not small:
        sc = max(PW / img.width, PH / img.height)
        big = img.resize((math.ceil(img.width * sc), math.ceil(img.height * sc)), Image.LANCZOS)
        left, top = (big.width - PW) // 2, (big.height - PH) // 2
        out = big.crop((left, top, left + PW, top + PH))
        fitted = False
    else:
        sc = max(PW / img.width, PH / img.height)
        bg = img.resize((math.ceil(img.width * sc), math.ceil(img.height * sc)))
        left, top = (bg.width - PW) // 2, (bg.height - PH) // 2
        bg = bg.crop((left, top, left + PW, top + PH)).filter(ImageFilter.GaussianBlur(40))
        bg = Image.eval(bg, lambda v: int(v * 0.4))
        fs = min(PW * 0.9 / img.width, PH * 0.9 / img.height)
        fg = img.resize((max(1, int(img.width * fs)), max(1, int(img.height * fs))), Image.LANCZOS)
        bg.paste(fg, ((PW - fg.width) // 2, (PH - fg.height) // 2))
        out = bg
        fitted = True
    out.save(png)
    fx, fy = _focal(out, 1.8)
    meta = {"png": str(png), "fx": fx, "fy": fy, "fitted": fitted, "small": small}
    meta_f.write_text(__import__("json").dumps(meta))
    return meta


# ----------------------------------------------------------------------------- overlays & cards

def _wrap(draw, text: str, font, max_w: float) -> list[str]:
    lines, cur = [], ""
    for wd in text.split():
        test = (cur + " " + wd).strip()
        if draw.textlength(test, font=font) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = wd
    return lines + ([cur] if cur else [])


def is_big(text: str) -> bool:
    t = text.strip()
    return bool(t) and len(t) <= 12 and "·" not in t and re.match(r"^[~≈>]?\s*\d", t) is not None


def overlay_png(text: str, W: int, H: int, out: Path, big: bool | None = None) -> Path:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    big = is_big(text) if big is None else big
    unit = min(W, H)
    if big:
        f = _font(int(unit * (0.12 if W > H else 0.10)))
        lines = _wrap(d, text, f, W * 0.84)
        lh = int(f.size * 1.25)
        total_h = lh * len(lines)
        y = (H - total_h) // 2 - int(H * 0.04)
        boxes = [d.textbbox((0, 0), l, font=f) for l in lines]
        bw = max(b[2] - b[0] for b in boxes)
        d.rounded_rectangle([(W - bw) // 2 - 50, y - 30, (W + bw) // 2 + 50, y + total_h + 30], 24, fill=(0, 0, 0, 150))
        for l, b in zip(lines, boxes):
            d.text(((W - (b[2] - b[0])) // 2 - b[0], y), l, font=f, fill=(255, 255, 255, 255))
            y += lh
    else:
        f = _font(int(unit * 0.048))
        lines = _wrap(d, text, f, W * 0.62)
        lh = int(f.size * 1.32)
        x0 = int(W * 0.06)
        y0 = int(H * (0.60 if W > H else 0.56)) - lh * (len(lines) - 1)
        bw = max(d.textlength(l, font=f) for l in lines)
        d.rectangle([x0 - 26, y0 - 22, x0 + bw + 30, y0 + lh * len(lines) + 10], fill=(10, 10, 14, 190))
        d.rectangle([x0 - 26, y0 - 22, x0 - 16, y0 + lh * len(lines) + 10], fill=(232, 180, 60, 255))
        for i, l in enumerate(lines):
            d.text((x0, y0 + i * lh), l, font=f, fill=(255, 255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def card_png(text: str, bg_asset: dict | None, W: int, H: int, out: Path) -> Path:
    """Text card: related background, blurred + darkened, big text in the middle."""
    out.parent.mkdir(parents=True, exist_ok=True)
    if bg_asset and bg_asset["kind"] == "video":
        frame = out.with_suffix(".frame.jpg")
        run(["ffmpeg", "-y", "-v", "error", "-ss", "1.5", "-i", bg_asset["path"], "-frames:v", "1", str(frame)])
        img = Image.open(frame).convert("RGB")
    elif bg_asset:
        img = Image.open(bg_asset["path"]).convert("RGB")
    else:
        img = Image.new("RGB", (W, H), (24, 20, 16))
    sc = max(W / img.width, H / img.height)
    img = img.resize((math.ceil(img.width * sc), math.ceil(img.height * sc)))
    left, top = (img.width - W) // 2, (img.height - H) // 2
    img = img.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(22))
    img = Image.eval(img, lambda v: int(v * 0.32))
    d = ImageDraw.Draw(img)
    unit = min(W, H)
    size = int(unit * (0.11 if len(text) < 30 else 0.075))
    f = _font(size)
    lines = _wrap(d, text, f, W * 0.82)
    while len(lines) > 4 and size > unit * 0.045:
        size = int(size * 0.88)
        f = _font(size)
        lines = _wrap(d, text, f, W * 0.82)
    lh = int(size * 1.28)
    y = (H - lh * len(lines)) // 2 - int(H * 0.05)
    d.rectangle([W * 0.08, y - int(size * 0.55), W * 0.08 + unit * 0.12, y - int(size * 0.45)], fill=(232, 180, 60))
    for l in lines:
        b = d.textbbox((0, 0), l, font=f)
        d.text(((W - (b[2] - b[0])) // 2 - b[0], y), l, font=f, fill=(255, 255, 255))
        y += lh
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


# ----------------------------------------------------------------------------- shot rendering

def render_shot(shot: dict, W: int, H: int, fps: int, out: Path, workdir: Path, overlay: Path | None,
                overlay_until: float, fade_in: bool) -> None:
    frames = shot["frames"]
    secs = frames / fps
    vs = load_settings()["video"]
    a = shot.get("asset")
    angle = shot["angle"]
    if shot["kind"] == "card" or a is None or a["kind"] == "image":
        if shot["kind"] == "card":
            src, fx, fy, fitted = shot["card"], 0.5, 0.5, False
            z0 = 1.0
        else:
            with _PLATE_LOCK:
                p = plate(a, W, H, workdir)
            src, fx, fy, fitted = p["png"], p["fx"], p["fy"], p["fitted"]
            z0 = ZOOM_STILL.get(angle, 1.04)
            if p["small"] or fitted:
                z0 = min(z0, 1.45)
        # Ken Burns direction alternates with the shot index: zoom in/out, drift left/right
        k = shot["index"]
        zin = k % 2 == 0
        drift = (1 if (k // 2) % 2 == 0 else -1) * 0.025
        amt = KB["amount"]
        prog = f"(1-pow(1-on/{frames},2))" if KB["ease"] else f"(on/{frames})"
        zexpr = (f"{z0:.4f}*(1+{amt}*{prog})" if zin else f"{z0:.4f}*(1+{amt}-{amt}*{prog})")
        xexpr = f"max(0,min(iw-iw/zoom,{fx:.4f}*iw-iw/zoom/2+{drift:.4f}*iw*on/{frames}))"
        yexpr = f"max(0,min(ih-ih/zoom,{fy:.4f}*ih-ih/zoom/2))"
        if shot["kind"] == "card":
            zexpr, xexpr, yexpr = f"(1+0.03*on/{frames})", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
            base = f"[0:v]scale={W * 4 // 3}:{H * 4 // 3},"
        else:
            base = "[0:v]"
        src_in = ["-i", src]
        chain = (f"{base}zoompan=z='{zexpr}':x='{xexpr}':y='{yexpr}':d={frames}:s={W}x{H}:fps={fps},"
                 f"setsar=1,format=yuv420p")
        inputs = src_in
    else:
        z = ZOOM_CLIP.get(angle, 1.0)
        src_len = media_duration(Path(a["path"])) or secs
        use = shot["use"]
        room = max(0.0, src_len - secs - 0.3)
        start = (0.4 + use * 2.9) % room if room > 0.5 else 0.0
        loop = ["-stream_loop", "-1"] if src_len < secs + 0.3 else []
        crop = f",crop=iw/{z}:ih/{z}:(iw-iw/{z})/2:(ih-ih/{z})/2,scale={W}:{H}" if z > 1.01 else ""
        chain = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}{crop},"
                 f"fps={fps},setsar=1,format=yuv420p")
        inputs = [*loop, "-ss", f"{start:.2f}", "-i", a["path"]]
    if fade_in:
        chain += ",fade=t=in:st=0:d=0.4"
    if overlay is not None and overlay_until > 0:
        inputs += ["-loop", "1", "-i", str(overlay)]
        chain += (f"[b];[1:v]format=rgba,fade=t=out:st={max(0.0, overlay_until - 0.3):.2f}:d=0.3:alpha=1[o];"
                  f"[b][o]overlay=0:0:enable='lt(t,{overlay_until:.2f})':format=auto,format=yuv420p")
    chain += "[v]"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", chain, "-map", "[v]",
         "-frames:v", str(frames), "-r", str(fps), "-an", "-c:v", "libx264", "-preset", vs["preset"],
         "-crf", str(vs["crf"]), "-pix_fmt", "yuv420p", str(out)])


# ----------------------------------------------------------------------------- main builder

def build(segments: list[dict], voice: dict, market_id: str, orientation: str, music_mood: str,
          flt: dict, workdir: Path, out: Path, srt_path: Path, max_line: int, fallback_query: str,
          style: str = "v1") -> dict:
    v2 = style == "v2"
    KB.update({"amount": 0.10, "ease": True} if v2 else {"amount": 0.07, "ease": False})
    if v2:
        style_v2.ensure_assets()
        style_v2.set_market(market_id)
    settings = load_settings()
    vs = settings["video"]
    size = vs["long"] if orientation == "landscape" else vs["short"]
    W, H, fps = size["width"], size["height"], vs["fps"]
    from .common import pick_font
    font = pick_font(settings, "latin")
    workdir.mkdir(parents=True, exist_ok=True)
    pool = AssetPool(flt)
    fallback = pool.for_beat({"query": fallback_query, "source": "any"}, 1, None)
    fallback = fallback[0] if fallback else None

    # 1) voice per beat → exact timeline
    beats, t = [], 0.0
    audios = []
    for si, seg in enumerate(segments):
        for bi, beat in enumerate(seg["beats"]):
            raw = workdir / "voice" / f"b{si:02d}_{bi:02d}.wav"
            spoken = beat.get("tts") or beat["text"].strip()
            if market_id == "vi" and not beat.get("tts"):
                from .vi_numbers import speak
                spoken = speak(spoken)
            dur = voice_mod.synthesize_cached(spoken, raw, voice)
            last = bi == len(seg["beats"]) - 1
            gap = SEG_GAP if last else BEAT_GAP
            if v2:
                gap = 0.25 if last else 0.08
            padded = workdir / "voice" / f"p{si:02d}_{bi:02d}.wav"
            tempo = float(beat.get("speed") or 1.0)
            af = (f"atempo={tempo}," if abs(tempo - 1) > 0.001 else "") + f"apad=pad_dur={gap}"
            if abs(tempo - 1) > 0.001:
                dur = dur / tempo
            run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af,
                 "-ar", "48000", "-ac", "2", str(padded)])
            total = media_duration(padded)
            beats.append({"seg": si, "idx": bi, "beat": beat, "start": t, "speech": dur, "end": t + total,
                          "heading": seg.get("heading") or seg.get("title", "")})
            audios.append(padded)
            t += total
    log(f"Lồng tiếng xong {len(beats)} beat, tổng {t / 60:.1f} phút")

    # 2) subtitles from beats
    rows = []
    for b in beats:
        rows += voice_mod.timed_lines(b["beat"]["text"].strip(), b["start"], b["speech"], market_id, max_line)
    voice_mod.write_srt(rows, srt_path)

    # 3) pictures: one cluster per beat
    shots_dir = workdir / "shots"
    shots_dir.mkdir(exist_ok=True)
    files, shot_log, jobs = [], [], []
    prev_angle, prev_asset = None, None
    seg_last_asset: dict[int, dict] = {}
    last_any = None
    stats = {"beats": len(beats), "clip": 0, "image": 0, "card": 0}
    for n_b, b in enumerate(beats):
        beat = b["beat"]
        f0, f1 = round(b["start"] * fps), round(b["end"] * fps)
        total_frames = max(1, f1 - f0)
        n = shot_count(total_frames / fps) if not v2 else max(1, min(8, round(total_frames / fps / style_v2.SHOT_SECONDS)))
        n = max(n, int(beat.get("min_shots") or 1))
        opening = b["idx"] == 0
        assets = pool.for_beat(beat, min(4 if v2 else 3, n), prev_asset)
        if not assets and v2:
            # v2: never a blank card — reuse the section's last pictures (a different angle is chosen below)
            reuse = seg_last_asset.get(b["seg"]) or last_any or fallback
            assets = [reuse] if reuse else []
        ov_text = (beat.get("overlay") or "").strip() if not v2 else ""
        if not assets:
            kind = "card"
            stats["card"] += 1
            bg = seg_last_asset.get(b["seg"]) or fallback
            card = card_png("" if v2 else (ov_text or beat.get("card") or b["heading"]), bg, W, H,
                            workdir / "cards" / f"c{n_b:03d}.png")
            angles, frames = ["card"], [total_frames]
            plan = [{"kind": "card", "card": str(card), "asset": None, "angle": "card", "frames": total_frames,
                     "index": n_b, "use": 0}]
            ov_text = ""
        else:
            kind = "clip" if any(a["kind"] == "video" for a in assets) else "image"
            stats[kind] += 1
            angles = angle_order(beat.get("shot_type", "wide"), n, opening)
            if angles[0] == prev_angle:
                angles = [angles[1], angles[0]] + angles[2:] if len(angles) > 1 else [ALTERNATE[angles[0]]]
            frames = split_frames(total_frames, angles)
            plan = []
            for k, (ang, fr) in enumerate(zip(angles, frames)):
                a = assets[k % len(assets)]
                plan.append({"kind": a["kind"], "asset": a, "angle": ang, "frames": fr, "index": n_b * 7 + k,
                             "use": pool.use(a)})
            seg_last_asset[b["seg"]] = assets[0]
            last_any = assets[0]
        ov_png = None
        if ov_text:
            ov_png = overlay_png(ov_text, W, H, workdir / "overlays" / f"o{n_b:03d}.png", beat.get("overlay_big"))
        t_in_beat = 0.0
        for k, sh in enumerate(plan):
            f = shots_dir / f"b{n_b:03d}_{k}.mp4"
            until = OVERLAY_SECONDS - t_in_beat if ov_png else 0
            until = min(until, sh["frames"] / fps)
            jobs.append((sh, W, H, fps, f, workdir, ov_png if until > 0.05 else None, until,
                         n_b == 0 and k == 0 and not v2))
            files.append(f)
            shot_log.append({"beat": n_b, "angle": sh["angle"], "asset": (sh["asset"] or {}).get("id", "card"),
                             "kind": sh["kind"], "seconds": round(sh["frames"] / fps, 2)})
            t_in_beat += sh["frames"] / fps
            prev_angle = sh["angle"]
            prev_asset = (sh["asset"] or {}).get("id")
        b["kind"] = kind
        b["assets"] = [{"id": a["id"], "title": a.get("title", ""), "credit": a["credit"], "page": a.get("page", ""),
                        "kind": a["kind"]} for a in assets]
        b["angles"] = angles
        if n_b % 10 == 0:
            log(f"Dựng beat {n_b + 1}/{len(beats)}")

    # render all shots in parallel (planning above stays sequential: angles, reuse counters)
    from concurrent.futures import ThreadPoolExecutor
    workers = int(settings["video"].get("parallel_shots", 4))
    log(f"Dựng {len(jobs)} cảnh, {workers} luồng song song")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(lambda j: render_shot(*j[:8], fade_in=j[8]), jobs))
    video = workdir / "video_only.mp4"
    _concat(files, video, workdir)
    voice_wav = workdir / "voice.wav"
    _concat(audios, voice_wav, workdir, copy=False)
    if v2:
        from .assemble import pick_music
        info = style_v2.build_ass(beats, W, H, workdir / "text.ass")
        from . import kho_sfx
        seed = out.parent.name + out.stem
        style_v2.mix(video, voice_wav, pick_music(music_mood), workdir / "text.ass", info["cues"], info["music_at"],
                     workdir, out, beds=kho_sfx.beds(beats, t + style_v2.END_SECONDS, seed),
                     cue_paths=kho_sfx.cue_files(info["cues"], seed))
    else:
        info = {}
        mix_final(video, voice_wav, music_mood, srt_path, workdir, out, orientation, font)

    # edit statistics: angle changes, neighbours with the same angle / same file
    same_angle = sum(1 for x, y in zip(shot_log, shot_log[1:]) if x["angle"] == y["angle"])
    same_file = sum(1 for x, y in zip(shot_log, shot_log[1:]) if x["asset"] == y["asset"] and x["asset"] != "card")
    stats.update({"shots": len(shot_log), "clusters": sum(1 for b in beats if b["kind"] != "card"),
                  "angle_changes": len(shot_log) - 1 - same_angle, "same_angle_neighbours": same_angle,
                  "same_file_neighbours": same_file, "duration": t, "text_cards": info.get("text_cards", 0)})
    timeline = [{"start": round(b["start"], 3), "end": round(b["end"], 3), "text": b["beat"]["text"],
                 "kind": b["kind"], "angles": b["angles"], "assets": b["assets"],
                 "overlay": b["beat"].get("overlay", ""), "seg": b["seg"]} for b in beats]
    write_json(out.with_name(out.stem + "_timeline.json"), {"stats": stats, "beats": timeline, "shots": shot_log})
    credits = [[{"id": a["id"], "credit": a["credit"], "page": a["page"]} for a in b["assets"]] for b in beats]
    first = next((pool.ready[a["id"]] for b in beats for a in b["assets"]
                  if a["id"] in pool.ready and b["angles"][0] in ("aerial", "wide", "beauty")), None)
    seg_starts = []
    for b in beats:
        if b["idx"] == 0:
            seg_starts.append(b["start"])
    return {"stats": stats, "credits": credits, "first_asset": first, "seg_starts": seg_starts}


# ----------------------------------------------------------------------------- contact sheet

def contact_sheet(video: Path, timeline_json: Path, out: Path, count: int = 24, cols: int = 4) -> Path:
    import json
    data = json.loads(timeline_json.read_text(encoding="utf-8"))
    beats = data["beats"]
    total = media_duration(video)
    tw = 480
    th = 270 if beats and total else 270
    cells = []
    tmp = out.parent / "_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        t = total * (i + 0.5) / count
        fr = tmp / f"f{i:02d}.jpg"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(fr)])
        img = Image.open(fr).convert("RGB")
        th = int(tw * img.height / img.width)
        img = img.resize((tw, th))
        b = next((x for x in beats if x["start"] <= t < x["end"]), beats[-1])
        cells.append((img, t, b))
    cap_h = 150
    rows = math.ceil(count / cols)
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + cap_h + 10) + 10), (245, 245, 245))
    d = ImageDraw.Draw(sheet)
    f = _font(15)
    fb = _font(17)
    for i, (img, t, b) in enumerate(cells):
        x = 10 + (i % cols) * (tw + 10)
        y = 10 + (i // cols) * (th + cap_h + 10)
        sheet.paste(img, (x, y))
        tag = f"#{i + 1}  {int(t // 60)}:{int(t % 60):02d}  [{b['kind']}]"
        d.text((x + 4, y + th + 4), tag, font=fb, fill=(20, 20, 20))
        lines = _wrap(d, b["text"], f, tw - 8)[:5]
        for k, l in enumerate(lines):
            d.text((x + 4, y + th + 28 + k * 22), l, font=f, fill=(60, 60, 60))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return out
