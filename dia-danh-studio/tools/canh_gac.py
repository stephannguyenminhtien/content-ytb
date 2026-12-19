"""Watchdog that lives ONLY on the Mac's own disk (anh 17/12: the NAS mount hung, every team incl. the fixer and the
Zalo bot froze on it, so nobody fixed or reported anything).

Never touches the NAS in this process: each NAS probe runs in a child with a time limit. Every minute:
  1. NAS probe. Silent > 5 min → Zalo alert (once an hour) naming the teams stuck on it. Recovery → Zalo.
  2. Stalled build: a dung_v6 build older than STALL_MIN that is NOT blocked on the NAS → kill it (the builder
     loop retries the job) and Zalo what was done. One blocked on the NAS is reported, not killed (kill can't free it).
  3. Disk: under 6 GB free → delete build scratch folders (<home>/_work/*, home from config/du-an.yaml) idle for more than 1 hour.
     Only scratch; never finished videos, never another thread's files.
Log: ~/DIA_DANH_STUDIO/logs/canh-gac.log. State: ~/DIA_DANH_STUDIO/logs/canh-gac.json (local).
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio import bao_zalo  # noqa: E402  (reads only the local .env)

from studio import du_an  # noqa: E402  (reads config/du-an.yaml in the repo, never the NAS)

HOME, NAS = du_an.HOME, str(du_an.NAS)
LOG = HOME / "logs" / "canh-gac.log"
STATE = HOME / "logs" / "canh-gac.json"
STALL_MIN = 120  # anh 19/12: tập dài (st-bangkok) bị tắt ở bước trộn âm cuối khi mốc là 60
NAS_ALERT_MIN = 5


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def zalo(state: dict, key: str, msg: str, every: int = 3600) -> None:
    if time.time() - state.get("z_" + key, 0) < every:
        return
    state["z_" + key] = time.time()
    ok = bao_zalo.gui(msg)
    log(f"Zalo {'đã gửi' if ok else 'KHÔNG gửi được'}: {msg[:120]}")


def nas_ok(timeout: int = 20) -> bool:
    try:
        p = subprocess.Popen(["/bin/ls", NAS], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
    except OSError:
        return False
    try:
        return p.wait(timeout=timeout) == 0
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # may stay stuck in the kernel; we just stop waiting on it
        except OSError:
            pass
        return False


def procs() -> list[dict]:
    out = subprocess.run(["/bin/ps", "-axo", "pid=,etime=,stat=,command="], capture_output=True, text=True).stdout
    rows = []
    for ln in out.splitlines():
        parts = ln.split(None, 3)
        if len(parts) < 4:
            continue
        pid, et, st, cmd = parts
        d, _, hms = et.rpartition("-")
        nums = [int(x) for x in hms.split(":")]
        while len(nums) < 3:
            nums.insert(0, 0)
        secs = (int(d) if d else 0) * 86400 + nums[0] * 3600 + nums[1] * 60 + nums[2]
        rows.append({"pid": int(pid), "secs": secs, "stat": st, "cmd": cmd})
    return rows


def ours_stuck_on_nas(ps: list[dict]) -> list[str]:
    names = {"xoay_vong": "đội dựng", "dung_v6": "đang dựng một tập", "tai_canh": "đội tải cảnh",
             "tu_sua": "đội tự sửa", "bot_zalo": "bot Zalo", "day_chuyen": "đội viết", "viet_lai": "viết lại CAN-SUA",
             "lam_lai_vi": "làm lại bản Việt", "theo_doi": "trang theo dõi"}
    hit = []
    for p in ps:
        if p["stat"].startswith("U"):
            for k, v in names.items():
                if k in p["cmd"] and v not in hit:
                    hit.append(v)
    return hit


def free_gb() -> float:
    return shutil.disk_usage(str(Path.home())).free / 1e9


def prune_scratch(idle_h: float = 1.0) -> float:
    freed = 0.0
    for d in (HOME / "_work").glob("*"):
        if not d.is_dir():
            continue
        try:
            newest = max((f.stat().st_mtime for f in d.rglob("*") if f.is_file()), default=d.stat().st_mtime)
        except OSError:
            continue
        if time.time() - newest > idle_h * 3600:
            size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
            shutil.rmtree(d, ignore_errors=True)
            freed += size / 1e9
            log(f"Xoá thư mục dựng tạm {d.name} ({size / 1e9:.1f} GB, không đổi >{idle_h:g} giờ)")
    return freed


def main() -> None:
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    log("Canh gác bắt đầu")
    while True:
        try:
            ps = procs()
            # 1. NAS
            if nas_ok():
                if state.get("nas_down_since"):
                    mins = (time.time() - state["nas_down_since"]) / 60
                    zalo(state, "nas_up", f"✅ Kênh YTB: NAS trả lời lại sau {mins:.0f} phút treo. Các đội chạy tiếp.", 0)
                    state.pop("nas_down_since", None)
            else:
                state.setdefault("nas_down_since", time.time())
                mins = (time.time() - state["nas_down_since"]) / 60
                if mins >= NAS_ALERT_MIN:
                    stuck = ours_stuck_on_nas(ps)
                    zalo(state, "nas_down", f"⛔ Kênh YTB: ổ NAS trên Mac mini không trả lời {mins:.0f} phút (mạng vẫn "
                                            f"thông). Đang đứng theo: {', '.join(stuck) or 'chưa rõ'}. Cách sửa: ngắt "
                                            "và nối lại ổ NAS_DATA (cần anh cho phép vì đụng việc luồng khác).")
            # 2. stalled builds
            for p in ps:
                if "dung_v6.py" in p["cmd"] and p["secs"] > STALL_MIN * 60:
                    slug = p["cmd"].split("--out", 1)[-1].split()[0].rsplit("/", 1)[-1] if "--out" in p["cmd"] else "?"
                    if p["stat"].startswith("U"):
                        zalo(state, "stall_nas_" + slug, f"⚠️ Kênh YTB: tập {slug} dựng {p['secs'] // 60} phút, đứng vì "
                                                         "chờ NAS (không tắt được khi NAS treo).")
                    else:
                        os.kill(p["pid"], signal.SIGTERM)
                        log(f"Tắt bản dựng đứng {slug} (pid {p['pid']}, {p['secs'] // 60} phút)")
                        zalo(state, "stall_" + slug, f"🔁 Kênh YTB: tập {slug} dựng quá {STALL_MIN} phút không xong, "
                                                     "canh gác đã tắt để đội dựng làm lại.", 0)
            # 3. disk
            if free_gb() < 6:
                freed = prune_scratch()
                if freed:
                    zalo(state, "disk", f"🧹 Kênh YTB: ổ Mac còn dưới 6 GB, canh gác đã xoá {freed:.1f} GB thư mục dựng "
                                        f"tạm. Còn trống {free_gb():.0f} GB.", 1800)
                elif free_gb() < 4:
                    zalo(state, "disk_low", f"⚠️ Kênh YTB: ổ Mac chỉ còn {free_gb():.1f} GB, không còn gì tạm để xoá.")
            STATE.write_text(json.dumps(state))
        except Exception as e:  # noqa: BLE001
            log(f"lỗi: {e}")
        time.sleep(60)


if __name__ == "__main__":
    main()
