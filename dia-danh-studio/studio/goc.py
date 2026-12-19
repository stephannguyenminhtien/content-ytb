"""Where the shared folders live right now: the NAS when it is mounted, else a local stand-in on the Mac's own disk
(anh 17/12: keep producing while the NAS is down, push everything to the NAS once it is back)."""
import subprocess
from pathlib import Path

from . import du_an

NAS = du_an.NAS
LOCAL = du_an.LOCAL
SUBDIRS = ("05_DAU_RA", "06_DU_LIEU", "07_NHAT_KY")


def nas_ok(timeout: int = 40) -> bool:
    try:
        return subprocess.run(["/bin/test", "-d", str(NAS / "07_NHAT_KY")], timeout=timeout).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def goc() -> Path:
    # anh 17/12 18:33: NAS only. The Mac stand-in is used only while anh approved it (data/ then points into LOCAL).
    import os
    data = Path(__file__).resolve().parent.parent / "data"
    try:
        on_mac = os.readlink(data).startswith(str(LOCAL))
    except OSError:
        on_mac = False
    if not on_mac or nas_ok():
        return NAS
    for d in SUBDIRS:
        (LOCAL / d).mkdir(parents=True, exist_ok=True)
    return LOCAL
