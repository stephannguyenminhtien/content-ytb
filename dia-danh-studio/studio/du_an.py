"""Project settings for the shared core "content ytb" (anh 17/12: one production system, many projects).

Every path and threshold that used to be written into the code for the 10 landmark channels now comes from
config/du-an.yaml. A missing file or key falls back to DEFAULTS, which are exactly the values the landmark
channels ran with before, so the running system behaves the same with or without the file.

Another project points the same code at its own settings with  CONTENT_YTB_DU_AN=/path/to/du-an.yaml.

Shell scripts read the same values with:  eval "$(python -m studio.du_an --sh)"
"""
from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS: dict = {
    "ten": "kenh-dia-danh",                                     # project id
    "nas_mount": "/Volumes/NAS_DATA",                           # the NAS share as mounted on the Mac
    "nas_root": "/Volumes/NAS_DATA/KENH_YTB_DIA_DANH",          # this project's data on the NAS
    "home": "~/DIA_DANH_STUDIO",                                 # Mac-side home: code, logs, scratch
    "local_standin": "{home}/tam-nas/KENH_YTB_DIA_DANH",         # data while the NAS is down
    "nguong": {
        "video_toi_thieu_giay": 480,         # export gate: finished video ≥ 8:00
        "storyboard_toi_thieu_giay": 495,    # storyboard gate: 8:15, so the video never ends under 8:00
        "tu_toi_thieu_en": 1150,             # ≈ 8 minutes at the real EN reading speed
        "do_lon_lufs": -14,                  # loudness target (YouTube reference)
    },
}


def _file() -> Path:
    env = os.environ.get("CONTENT_YTB_DU_AN")
    return Path(env).expanduser() if env else ROOT / "config" / "du-an.yaml"


def load(path: Path | None = None) -> dict:
    """DEFAULTS overlaid with the project file (one level deep for `nguong`)."""
    path = path or _file()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    raw = raw or {}
    cfg = {**DEFAULTS, **{k: v for k, v in raw.items() if k != "nguong"}}
    cfg["nguong"] = {**DEFAULTS["nguong"], **(raw.get("nguong") or {})}
    return cfg


def _resolve(cfg: dict) -> dict:
    home = Path(os.path.expanduser(str(cfg["home"])))
    return {
        "TEN": str(cfg["ten"]),
        "NAS_MOUNT": Path(os.path.expanduser(str(cfg["nas_mount"]))),
        "NAS": Path(os.path.expanduser(str(cfg["nas_root"]))),
        "HOME": home,
        "LOCAL": Path(os.path.expanduser(str(cfg["local_standin"]).format(home=home))),
    }


CFG = load()
_R = _resolve(CFG)
TEN: str = _R["TEN"]
NAS_MOUNT: Path = _R["NAS_MOUNT"]
NAS: Path = _R["NAS"]
HOME: Path = _R["HOME"]
LOCAL: Path = _R["LOCAL"]
NGUONG: dict = CFG["nguong"]
VIDEO_MIN_S: int = int(NGUONG["video_toi_thieu_giay"])
STORYBOARD_MIN_S: int = int(NGUONG["storyboard_toi_thieu_giay"])
MIN_WORDS_EN: int = int(NGUONG["tu_toi_thieu_en"])
LUFS: float = float(NGUONG["do_lon_lufs"])


def home(*parts: str) -> Path:
    """A path under the Mac-side home, e.g. home("_work", "vi-rome")."""
    return HOME.joinpath(*parts)


def loudnorm() -> str:
    """The ffmpeg loudness filter every render uses (target from the project file)."""
    return f"loudnorm=I={LUFS:g}:TP=-1.5:LRA=11"


def sh_exports() -> str:
    pairs = {"CY_TEN": TEN, "CY_NAS_MOUNT": NAS_MOUNT, "CY_NAS": NAS, "CY_HOME": HOME, "CY_LOCAL": LOCAL}
    return "\n".join(f"{k}={shlex.quote(str(v))}" for k, v in pairs.items())


if __name__ == "__main__":
    if "--sh" in sys.argv:
        print(sh_exports())
    else:
        for k in ("TEN", "NAS_MOUNT", "NAS", "HOME", "LOCAL"):
            print(f"{k:10} {globals()[k]}")
        print(f"{'NGUONG':10} {NGUONG}")
