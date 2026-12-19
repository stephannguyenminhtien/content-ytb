"""Shared helpers: config, env, paths, logging, ffmpeg wrappers."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import yaml

from .du_an import home as _du_an_home

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path | None = None) -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win. Refuses to run without the owner's keys."""
    from .kiem_khoa import bat_buoc
    bat_buoc()
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


def load_settings() -> dict:
    return yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))


def load_channels() -> tuple[dict, list[dict]]:
    raw = yaml.safe_load((ROOT / "config" / "channels.yaml").read_text(encoding="utf-8"))
    defaults = raw.get("defaults", {})
    channels = []
    for ch in raw["channels"]:
        merged = {**defaults, **ch}
        channels.append(merged)
    return defaults, channels


def get_channel(channel_id: str) -> dict:
    _, channels = load_channels()
    for ch in channels:
        if ch["id"] == channel_id:
            return ch
    raise SystemExit(f"Không có kênh '{channel_id}'. Các kênh: {[c['id'] for c in channels]}")


def path_of(key: str) -> Path:
    p = ROOT / load_settings()["paths"][key]
    rel = str(load_settings()["paths"][key])
    if os.environ.get("STUDIO_DATA_DIR") and (rel == "data" or rel.startswith("data/")):
        # anh 17/12 23:42: đội viết lưu tạm trên Mac, mai chuyển NAS. Cả data/cache (tìm cảnh) cũng ở Mac:
        # 18/12 01:06 đội viết kẹt ở open() trên NAS khi đếm cảnh vì data/cache vẫn trỏ NAS.
        p = Path(os.path.expanduser(os.environ["STUDIO_DATA_DIR"])) / rel[len("data"):].lstrip("/")
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError:
        if key != "music":
            raise
        p = ROOT / "assets" / "music"  # NAS down: local licensed stash
        p.mkdir(parents=True, exist_ok=True)
    return p


def slugify(text: str, max_len: int = 60) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:max_len].strip("-") or "video"


def landmark_key(name: str, country: str = "") -> str:
    return slugify(f"{name}-{country}" if country else name, 80)


def read_json(path: Path, default=None):
    """NAS (SMB) reads can time out while another process rewrites the file: retry, and for cache files fall
    back to `default` (a cache miss) instead of failing the whole build."""
    import time as _t
    for attempt in range(4):
        try:
            if not path.exists():
                return default
            return json.loads(path.read_text(encoding="utf-8"))
        except (TimeoutError, OSError, json.JSONDecodeError):
            if attempt == 3:
                if "cache" in path.parts:
                    return default
                raise
            _t.sleep(3 * (attempt + 1))
    return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    import os
    import threading
    # unique temp name: two builds (EN + VI) running at once may write the same cache entry
    import time as _t
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.{threading.get_ident()}.tmp")
    for attempt in range(4):  # the NAS (SMB) sometimes drops a write: retry instead of failing the whole video
        try:
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
            return
        except FileNotFoundError:
            if path.exists():
                return
            if attempt == 3:
                raise
        except OSError:
            if attempt == 3:
                raise
        _t.sleep(2 * (attempt + 1))


def log(msg: str) -> None:
    print(f"[studio] {msg}", flush=True)


# ---------- ffmpeg ----------

def require_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"Chưa cài {tool}. Xem README mục Cài đặt.")


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.splitlines()[-15:])
        raise RuntimeError(f"Lệnh lỗi: {' '.join(cmd[:6])}...\n{tail}")


def media_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    ).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def has_video_stream(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type",
         "-of", "csv=p=0", str(path)], capture_output=True, text=True,
    ).stdout
    return "video" in out


def pick_font(settings: dict, script: str = "latin") -> str | None:
    key = "fonts_cjk" if script == "cjk" else "fonts"
    for f in settings["video"].get(key, []):
        p = Path(f)
        if not p.is_absolute():
            p = ROOT / p
        if p.exists():
            return str(p)
    return None


def run_to(cmd_without_out: list, out: Path) -> Path:
    """Run ffmpeg writing to the local disk first, then move to `out` (writing MP4 straight to the NAS
    over SMB fails at random with 'Bad file descriptor' when the moov atom is moved for faststart)."""
    import shutil
    import tempfile
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="dds_", dir=str(_du_an_home("_tmp"))))
    local = tmpdir / out.name
    try:
        run(cmd_without_out + [str(local)])
        # SMB on the NAS fails at random when overwriting a big file in place: copy to a new name, then rename
        import time as _t
        for attempt in range(6):
            part = out.with_name(f".{out.name}.{attempt}.part")
            try:
                part.unlink(missing_ok=True)
                with open(local, "rb") as src, open(part, "wb") as dst:
                    shutil.copyfileobj(src, dst, 8 << 20)
                if part.stat().st_size != local.stat().st_size:
                    raise OSError("bản chép lên NAS không đủ dung lượng")
                out.unlink(missing_ok=True)
                part.rename(out)
                break
            except OSError:
                part.unlink(missing_ok=True)
                if attempt == 5:
                    raise
                _t.sleep(5 * (attempt + 1))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return out
