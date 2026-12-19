"""anh 17/12: clean the disk automatically after every finished video.

Only raw downloaded footage in the cache is removed (it can be downloaded again from Pixabay/Wikimedia).
Finished videos, Shorts, scripts and logs are never touched. Clips fetched in the last hours are kept,
because the fetch team downloads them for scripts still waiting in the build queue."""
from __future__ import annotations

import datetime as dt
import shutil
import time
from pathlib import Path

from .common import path_of


def free_gb() -> float:
    return shutil.disk_usage(str(Path.home())).free / 1e9


def prune_footage(reason: str, keep_hours: float = 3.0) -> int:
    """17/12: clips are matched to the waiting scripts' shot lists; only clips no waiting script needs go."""
    return prune_built(reason)


def prune_footage_by_age(reason: str, keep_hours: float = 3.0) -> int:
    """Old rule (unused): delete the oldest raw clips until the footage cache is under its cap."""
    from .goc import LOCAL
    local_mode = str(path_of("data").resolve()).startswith(str(LOCAL))
    # anh 17/12: footage lives on the NAS; on the Mac only while the NAS is down, and then capped
    tight = free_gb() < 15 or local_mode
    cap = (2 if tight else 6) * 1e9  # under 15 GB free: clean harder
    keep_after = time.time() - (1.0 if tight else keep_hours) * 3600
    # anh 17/12: only clips of episodes already built may go. Everything fetched since the oldest script still
    # waiting in the queues was fetched for a waiting script, so it stays.
    data = path_of("data")
    for q in ("kich-ban-cho", "kich-ban-ra-soat"):
        for j in (data / q).glob("*.json") if (data / q).exists() else []:
            for m in (j, j.with_suffix(".tai-xong")):
                if m.exists():
                    keep_after = min(keep_after, m.stat().st_mtime - 600)
    folder = path_of("cache") / "footage"
    if not folder.exists():
        return 0
    files = []
    for p in folder.rglob("*"):
        if p.is_file() and not p.name.endswith(".part"):
            try:
                st = p.stat()
            except OSError:
                continue
            files.append((max(st.st_mtime, st.st_atime), st.st_size, p))
    total = sum(f[1] for f in files)
    freed = n = 0
    for used, size, p in sorted(files):
        if total - freed <= cap:
            break
        if used > keep_after:
            continue  # fetched for a script still in the queue
        try:
            p.unlink()
            freed += size
            n += 1
        except OSError:
            pass
    try:
        from .goc import goc
        with (goc() / "07_NHAT_KY" / "don-o.log").open("a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\t{reason}\txoá {n} clip thô\tgiải phóng {freed / 1e9:.1f} GB\t"
                    f"ổ còn {free_gb():.0f} GB\n")
    except OSError:
        pass
    return freed


def _clip_files() -> dict[str, set[str]]:
    """clip id → cache file names, rebuilt from the cached search results (file name = sha1(url)[:20] + suffix)."""
    import hashlib
    import json
    m: dict[str, set[str]] = {}
    for f in (path_of("cache") / "footage" / "search-beats").glob("*.json"):
        try:
            hits = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for h in hits if isinstance(hits, list) else []:
            u, i = h.get("url"), h.get("id")
            if u and i:
                suf = Path(u.split("?")[0]).suffix or ".mp4"
                m.setdefault(i, set()).add(hashlib.sha1(u.encode()).hexdigest()[:20] + suf)
    return m


def prune_built(reason: str, folder: Path | None = None) -> int:
    """Delete raw clips not needed by any script still waiting (review or build queue). Clips downloaded in the
    last hour are kept (a download in progress). Finished videos are never touched."""
    import json
    data = path_of("data")
    clips = _clip_files()
    keep: set[str] = set()
    for q in ("kich-ban-cho", "kich-ban-ra-soat"):  # paused scripts fetch again if they are ever resumed
        for j in (data / q).glob("*.json") if (data / q).exists() else []:
            lst = j.with_suffix(".danh-sach-canh")
            if q == "kich-ban-ra-soat" and not lst.exists():
                continue  # not fetched yet: nothing of it in the cache to protect
            if not lst.exists():
                return 0  # a waiting script whose clip list is unknown: do not risk it
            try:
                for row in json.loads(lst.read_text(encoding="utf-8")):
                    for c in row.get("canh", []):
                        keep |= clips.get(c.get("clip", ""), set())
            except (OSError, ValueError):
                return 0
    folder = folder or path_of("cache") / "footage"
    recent = time.time() - 3600
    freed = n = 0
    for p in folder.iterdir():
        if not p.is_file() or p.name in keep or p.name.endswith(".part"):
            continue
        try:
            st = p.stat()
            if st.st_mtime > recent:
                continue
            p.unlink()
            freed += st.st_size
            n += 1
        except OSError:
            pass
    try:
        from .goc import goc
        with (goc() / "07_NHAT_KY" / "don-o.log").open("a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\t{reason}\txoá {n} clip thô không thuộc tập nào đang chờ\t"
                    f"giải phóng {freed / 1e9:.1f} GB\tổ còn {free_gb():.0f} GB\n")
    except OSError:
        pass
    return freed


def prune_work(reason: str, idle_hours: float = 2.0) -> int:
    """Delete per-episode build scratch folders (<home>/_work/*, home from config/du-an.yaml) untouched for idle_hours.
    The episode being built writes there constantly, so it is never idle; finished videos live on the NAS."""
    import shutil
    from .du_an import home
    work = home("_work")
    cutoff = time.time() - idle_hours * 3600
    freed = n = 0
    for d in work.iterdir() if work.exists() else []:
        if not d.is_dir():
            continue
        try:
            files = [p for p in d.rglob("*") if p.is_file()]
            newest = max((p.stat().st_mtime for p in files), default=d.stat().st_mtime)
            if newest > cutoff:
                continue
            size = sum(p.stat().st_size for p in files)
        except OSError:
            continue
        shutil.rmtree(d, ignore_errors=True)
        freed += size
        n += 1
    if n:
        try:
            from .goc import goc
            with (goc() / "07_NHAT_KY" / "don-o.log").open("a", encoding="utf-8") as f:
                f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\t{reason}\txoá {n} thư mục dựng tạm\t"
                        f"giải phóng {freed / 1e9:.1f} GB\tổ còn {free_gb():.0f} GB\n")
        except OSError:
            pass
    return freed
