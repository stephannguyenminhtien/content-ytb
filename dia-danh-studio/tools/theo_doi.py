"""Read-only progress screen for the 10-channel landmark system (anh 17/12: "màn hình hiện % quá trình").

Two parts, because macOS blocks launchd jobs from reading /Volumes/NAS_DATA (TCC "Network Volumes"):
  thu      collector loop (started detached by khoi-dong.sh, like the teams): every 10 s it reads queues, logs,
           processes and disks, and writes ~/DIA_DANH_STUDIO/theo-doi/trang-thai.json
  phuc-vu  web server for launchd (KeepAlive): serves the page + that JSON on 0.0.0.0:8788 (LAN + loopback); when the collector
           has stopped it collects by itself (local files only) and says so on the page
  mot      print one snapshot (debug)

LAN: http://<mac-lan-ip>:8788 · tailnet: tailscale serve --bg --http=8790 http://127.0.0.1:8788
Strictly read-only: no buttons, no writes outside theo-doi/, never reads .env or any key. Stdlib only (runs on the
system /usr/bin/python3 3.9 as well as the venv), no Claude, no Gemini.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
HOME = Path.home()
try:  # project paths from config/du-an.yaml; launchd may run a python without PyYAML, then the old defaults apply
    sys.path.insert(0, str(APP))
    from studio import du_an as _du_an
    STUDIO, NAS, LOCAL, NAS_MOUNT = _du_an.HOME, _du_an.NAS, _du_an.LOCAL, _du_an.NAS_MOUNT
except Exception:  # noqa: BLE001
    STUDIO = HOME / "DIA_DANH_STUDIO"
    NAS = Path("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH")
    LOCAL = STUDIO / "tam-nas" / "KENH_YTB_DIA_DANH"
    NAS_MOUNT = Path("/Volumes/NAS_DATA")
OUT_DIR = STUDIO / "theo-doi"
SNAP = OUT_DIR / "trang-thai.json"
PORT = int(os.environ.get("THEO_DOI_PORT", "8788"))  # tailnet :8790 proxies here (tailscale owns 100.x:8790)
GOAL = 100  # scripts that pass the gate
ZALO_SEND_SINCE = "2026-12-17 05:43"  # commit "xong tập là bot Zalo gửi thẳng video": every finished episode is sent
QUEUES = ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-da-dung", "kich-ban-tam-dung")
TEAMS = [  # role, Vietnamese name, where its last activity shows
    ("writer", "Đội viết kịch bản"),
    ("fetcher", "Đội tải cảnh"),
    ("builder", "Đội dựng"),
    ("fixer", "Đội tự sửa"),
    ("bot", "Bot Zalo"),
]


# ---------------------------------------------------------------- small helpers
def now() -> dt.datetime:
    return dt.datetime.now()


def nas_ok(timeout: int = 5) -> bool:
    box: dict = {}

    def run() -> None:
        try:
            box["ok"] = subprocess.run(["/bin/test", "-d", str(NAS / "07_NHAT_KY")], timeout=timeout).returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            box["ok"] = False

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(timeout + 1)  # a hung SMB mount can keep the child stuck in the kernel: give up waiting
    return box.get("ok", False)


def readable(p: Path) -> bool:
    try:
        os.listdir(p)
        return True
    except OSError:
        return False


def tail(p: Path, max_bytes: int = 300_000) -> list[str]:
    try:
        with p.open("rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            return f.read().decode("utf-8", errors="ignore").splitlines()
    except OSError:
        return []


def mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def ago(ts: float) -> str:
    if not ts:
        return "chưa có"
    s = int(time.time() - ts)
    if s < 60:
        return f"{s} giây trước"
    if s < 3600:
        return f"{s // 60} phút trước"
    if s < 86400:
        return f"{s // 3600} giờ {s % 3600 // 60} phút trước"
    return f"{s // 86400} ngày trước"


def slug_of(p: Path) -> str:
    stem = p.name[:-5] if p.name.endswith(".json") else p.stem
    m = re.match(r"^\d{8,14}_(.+)$", stem)
    return m.group(1) if m else stem


def gb(n: float) -> float:
    return round(n / 1e9, 1)


# ---------------------------------------------------------------- collection
def roots(nas_up: bool) -> tuple[str, list[Path]]:
    """Mode ('tam' = local stand-in, 'nas') and the shared roots to read, active one first."""
    try:
        link = os.readlink(APP / "data")
    except OSError:
        link = ""
    mode = "tam" if link.startswith(str(LOCAL)) else "nas"
    rs = []
    for r in ((LOCAL, NAS) if mode == "tam" else (NAS, LOCAL)):
        if r == NAS and not nas_up:
            continue
        if readable(r / "06_DU_LIEU") or readable(r / "07_NHAT_KY"):
            rs.append(r)
    return mode, rs


def scripts(rs: list[Path]) -> dict:
    rank = {"kich-ban-da-dung": 4, "kich-ban-cho": 3, "kich-ban-ra-soat": 2, "kich-ban-tam-dung": 1}
    best: dict[str, str] = {}
    building = []
    for r in rs:
        for q in QUEUES:
            d = r / "06_DU_LIEU" / q
            try:
                files = list(d.glob("*.json"))
            except OSError:
                continue
            for p in files:
                s = slug_of(p)
                if rank[q] > rank.get(best.get(s, ""), 0):
                    best[s] = q
        if r == rs[0]:
            try:
                building = [slug_of(p) for p in (r / "06_DU_LIEU" / "kich-ban-cho").glob("*.dang-dung")]
            except OSError:
                pass
    cnt = {q: sorted(s for s, v in best.items() if v == q) for q in QUEUES}
    passed = len(cnt["kich-ban-cho"]) + len(cnt["kich-ban-da-dung"])
    return {
        "da_viet": len(best),
        "qua_cong": passed,
        "cho_ra_soat": len(cnt["kich-ban-ra-soat"]),
        "cho_dung": len([s for s in cnt["kich-ban-cho"] if s not in building]),
        "da_dung": len(cnt["kich-ban-da-dung"]),
        "tam_dung": len(cnt["kich-ban-tam-dung"]),
        "muc_tieu": GOAL,
        "phan_tram": min(100, round(passed * 100 / GOAL)),
        "ds_cho_dung": [s for s in cnt["kich-ban-cho"] if s not in building],
        "ds_tam_dung": cnt["kich-ban-tam-dung"],
    }


def finished_videos(rs: list[Path]) -> list[str]:
    """Episodes that really exist as a finished video: 05_DAU_RA/KENH/<kênh>/<tập>/ with video.mp4 + DANG-BAI.txt.
    Counted once per episode folder across NAS + Mac (a rebuilt script such as '-sua' lands in the same folder)."""
    eps: set[str] = set()
    for r in rs:
        kenh = r / "05_DAU_RA" / "KENH"
        try:
            folders = [f for ch in kenh.iterdir() if ch.is_dir() for f in ch.iterdir() if f.is_dir()]
        except OSError:
            continue
        for f in folders:
            try:
                if (f / "video.mp4").is_file() and (f / "DANG-BAI.txt").is_file():
                    eps.add(f"{f.parent.name}/{f.name}")
            except OSError:
                pass
    return sorted(eps)


def report_rows(rs: list[Path]) -> list[dict]:
    seen, rows = set(), []
    for r in rs:
        for ln in tail(r / "05_DAU_RA" / "BAO-CAO.md", 2_000_000):
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            if len(c) >= 6 and c[0][:4].isdigit():
                key = (c[0], c[1])
                if key not in seen:
                    seen.add(key)
                    rows.append({"luc": c[0], "tap": c[1], "dai": c[2], "ket_luan": c[5].replace("*", ""),
                                 "kenh": (Path(c[6]).parent.name if len(c) > 6 else "")})
    rows.sort(key=lambda x: x["luc"])
    return rows


def avg_build_minutes() -> float:
    mins = [float(m.group(1)) for ln in tail(STUDIO / "logs" / "builder.out", 60_000)
            for m in [re.search(r"^OK .* ([\d.]+) phút", ln)] if m]
    mins = mins[-6:]
    return sum(mins) / len(mins) if mins else 13.0


def build_progress(rs: list[Path], slug: str, avg_min: float) -> dict:
    start = 0.0
    for r in rs[:1]:
        for p in (r / "06_DU_LIEU" / "kich-ban-cho").glob(f"*_{slug}.dang-dung"):
            start = max(start, mtime(p))
    logs = []
    for r in rs:
        try:
            logs += list((r / "07_NHAT_KY").glob(f"*_{slug}-en*.log"))
        except OSError:
            pass
    log = max(logs, key=mtime) if logs else None
    if log and start and mtime(log) < start - 60:
        log = None  # the newest log belongs to an earlier attempt
    lines = tail(log) if log else []
    text = "\n".join(lines)
    beats = shots_total = 0
    m = re.search(r"Lồng tiếng xong (\d+) beat", text)
    if m:
        beats = int(m.group(1))
    m = re.search(r"Dựng (\d+) cảnh", text)
    if m:
        shots_total = int(m.group(1))
    works = sorted(STUDIO.glob(f"_work/*_{slug}"), key=mtime)
    shots_done = 0
    if works:
        try:
            shots_done = len([f for f in (works[-1] / "long" / "shots").glob("*.mp4")
                              if not start or mtime(f) >= start - 5])  # a retry reuses the folder: count this attempt only
        except OSError:
            pass
    shots_done = min(shots_done, shots_total)  # 0 until this attempt has planned its shots
    # stage gives a window, elapsed time vs the average build places the bar inside it (Istanbul 13.2 min: shots done
    # in ~2 min, long video at 53 %, English part done at 72 %, Vietnamese track at ~98 %)
    stage, lo, hi = "chuẩn bị, lồng tiếng", 0, 12
    if beats:
        stage, lo, hi = "lồng tiếng xong, chia cảnh", 8, 15
    if shots_total:
        frac = shots_done / shots_total
        stage, lo, hi = ("dựng cảnh", 10 + round(30 * frac), 45) if frac < 1 else ("ghép video dài", 40, 52)
    if "Video dài xong" in text:
        stage, lo, hi = "làm Shorts và bản điện thoại", 53, 72
    if "XONG sau" in text:
        stage, lo, hi = "làm bản tiếng Việt", 72, 95
    if "Bản âm thanh vi" in text:
        stage, lo, hi = "kiểm tra cuối, gửi Zalo", 95, 99
    by_time = (time.time() - start) / (avg_min * 60) * 100 if start else 0
    pct = round(min(max(by_time, lo), hi))
    cau = round(beats * shots_done / shots_total) if shots_total else 0
    if "Video dài xong" in text:
        cau = beats
    eta = start + avg_min * 60 if start else 0
    # anh 17/12: a build stuck at 0/89 for 91 min showed "còn ~0 phút". Past 2x the average it is stuck, not almost done.
    if start and time.time() - start > 2 * avg_min * 60:
        stage = f"ĐANG KẸT ({round((time.time() - start) / 60)} phút, gấp {(time.time() - start) / 60 / avg_min:.0f} lần bình thường; canh gác đang xử lý)"
        return {"slug": slug, "phan_tram": pct, "buoc": stage, "cau_xong": cau, "cau_tong": beats,
                "canh_xong": shots_done, "canh_tong": shots_total, "bat_dau": start,
                "bat_dau_txt": dt.datetime.fromtimestamp(start).strftime("%H:%M"), "du_kien_txt": "quá hạn",
                "con_lai_phut": None, "tb_phut": round(avg_min, 1), "ket": True}
    return {"slug": slug, "phan_tram": pct, "buoc": stage, "cau_xong": cau, "cau_tong": beats,
            "canh_xong": shots_done, "canh_tong": shots_total, "bat_dau": start,
            "bat_dau_txt": dt.datetime.fromtimestamp(start).strftime("%H:%M") if start else "",
            "du_kien_txt": dt.datetime.fromtimestamp(eta).strftime("%H:%M") if eta else "",
            "con_lai_phut": max(0, round((eta - time.time()) / 60)) if eta else None,
            "tb_phut": round(avg_min, 1)}


def procs() -> list[list[str]]:
    out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    return [r for r in (ln.split(None, 2) for ln in out.splitlines()) if len(r) == 3]


def builder_note(rs: list[Path]) -> str:
    """What the builder did last when nothing is being built right now (OK / THU-LAI / LOI line of xoay-vong.log)."""
    for r in rs:
        for ln in reversed(tail(r / "07_NHAT_KY" / "xoay-vong.log", 20_000)):
            c = ln.split("\t")
            if len(c) >= 4:
                what = {"OK": "xong", "THU-LAI": "lỗi, sẽ dựng lại", "LOI": "lỗi"}.get(c[1], c[1])
                return f"giữa hai lượt · lần trước ({c[0][11:]}): {Path(c[3]).name} {what}"
    return "chờ kịch bản"


def teams(rs: list[Path], ps: list[list[str]], writer_state: dict) -> list[dict]:
    data = APP / "data"
    flag_all = (data / "DUNG.flag").exists()
    act = {
        "writer": max(mtime(STUDIO / "logs" / "writer.out"), *(mtime(r / "07_NHAT_KY" / "day-chuyen.log") for r in rs)),
        "fetcher": max(mtime(STUDIO / "logs" / "fetcher.out"), *(mtime(r / "07_NHAT_KY" / "tai-canh.log") for r in rs)),
        "builder": max([mtime(STUDIO / "logs" / "builder.out")] +
                       [mtime(p) for r in rs for p in (r / "07_NHAT_KY").glob("20*.log")]),
        "fixer": max(mtime(STUDIO / "logs" / "fixer.out"), *(mtime(r / "07_NHAT_KY" / "tu-sua.log") for r in rs)),
        "bot": mtime(STUDIO / "logs" / "bot.out"),
    }
    doing = {
        "writer": (f"{writer_state.get('dang_lam', '')} · {writer_state.get('buoc', '')}".strip(" ·")
                   if writer_state.get("dang_lam") else "chờ đề tài"),
        "fetcher": next((ln[20:120] for ln in reversed(tail(rs[0] / "07_NHAT_KY" / "tai-canh.log", 20_000)) if ln.strip()), "")
        if rs else "",
        "builder": ", ".join(slug_of(p) for p in (data / "kich-ban-cho").glob("*.dang-dung")) or builder_note(rs),
        "fixer": next((ln[20:120] for ln in reversed(tail(STUDIO / "logs" / "fixer.out", 20_000)) if ln.strip()), ""),
        "bot": next((ln[:80] for ln in reversed(tail(STUDIO / "logs" / "bot.out", 20_000)) if "nhận:" in ln or "trả lời" in ln), ""),
    }
    res = []
    for role, vi in TEAMS:
        svc = next((r[0] for r in ps if r[2].rstrip().endswith(f"tools/dich_vu.sh {role}")), None)
        flag = (data / f"DUNG-{role}.flag").exists()
        if not svc:
            st, ok = "TẮT", False
        elif (flag or flag_all) and role != "bot":
            st, ok = "tạm dừng (cờ dừng)", False
        else:
            st, ok = "đang chạy", True
        res.append({"role": role, "ten": vi, "trang_thai": st, "ok": ok, "lan_cuoi": act.get(role, 0),
                    "lan_cuoi_txt": ago(act.get(role, 0)), "dang_lam": doing.get(role, "")})
    return res


def sync_status(mode: str, nas_up: bool) -> dict:
    last = ""
    for ln in reversed(tail(STUDIO / "logs" / "fixer.out", 200_000)):
        if "đồng bộ" in ln.lower() or "đẩy dữ liệu" in ln.lower() or "lưu tạm" in ln.lower():
            last = ln[:160]
            break
    if mode == "tam":
        st = "đang lưu tạm trên Mac, chờ đẩy lên NAS" if nas_up else "NAS mất kết nối, đang lưu tạm trên Mac"
        ok = False
        if nas_up:  # NAS is back: say what is happening now, not the old warning line
            import subprocess as _sp
            r = _sp.run(["pgrep", "-f", "rsync -a --update " + str(LOCAL)], capture_output=True, text=True)
            pids = r.stdout.split()
            if pids:
                et = _sp.run(["ps", "-o", "etime=", "-p", pids[0]], capture_output=True, text=True).stdout.strip()
                st = f"NAS đã kết nối lại, đang chép kho tạm lên NAS (đã chạy {et})"
                last = f"{time.strftime('%Y-%m-%d %H:%M:%S')} đang chép, xong và kiểm đủ tệp thì tự quay về NAS"
    else:
        st, ok = ("đang ghi thẳng lên NAS", True) if nas_up else ("NAS mất kết nối", False)
    return {"ten": "Đồng bộ NAS", "trang_thai": st, "ok": ok, "lan_cuoi_txt": last[:19] if last else "",
            "dang_lam": last[20:] if last else ""}


def disk(path: str, timeout: int = 8) -> dict | None:
    try:
        out = subprocess.run(["/bin/df", "-k", path], capture_output=True, text=True, timeout=timeout).stdout.splitlines()
        f = out[-1].split()
        total, used, free = int(f[1]) * 1024, int(f[2]) * 1024, int(f[3]) * 1024
        return {"tong_gb": gb(total), "trong_gb": gb(free), "dung_pt": round(used * 100 / max(1, used + free))}
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError):
        return None


def pass_rate(rs: list[Path], hours: int = 24) -> dict:
    since = (now() - dt.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    seen, ok, bad = set(), 0, 0
    for r in rs:
        for ln in tail(r / "07_NHAT_KY" / "day-chuyen.log", 1_000_000):
            if ln[:16] < since or ln in seen:
                continue
            seen.add(ln)
            if "đạt storyboard → đã vào hàng chờ" in ln:
                ok += 1
            elif "KHÔNG ĐẠT sau 3 vòng" in ln:
                bad += 1
    tot = ok + bad
    return {"dat": ok, "tong": tot, "phan_tram": round(ok * 100 / tot) if tot else None, "gio": hours}


def alerts(rs: list[Path], tms: list[dict], sync: dict, mac: dict | None, nas_up: bool) -> tuple[list[str], list[str]]:
    open_ = []
    data = APP / "data"
    if (data / "DUNG.flag").exists():
        open_.append("Cả dây chuyền đang TẠM DỪNG (có DUNG.flag).")
    for t in tms:
        if not t["ok"]:
            open_.append(f"{t['ten']}: {t['trang_thai']}.")
    if not nas_up:
        open_.append("NAS NAS_DATA đang mất kết nối với Mac mini.")
    elif not sync["ok"]:
        open_.append("Dữ liệu đang lưu tạm trên Mac, chưa đẩy lên NAS.")
    if mac and mac["trong_gb"] < 25:
        open_.append(f"Ổ Mac còn {mac['trong_gb']:.0f} GB trống (dưới 12 GB các đội tự dừng).")
    b = next((t for t in tms if t["role"] == "builder"), None)
    if b and b["ok"] and not b["dang_lam"].startswith(("chờ", "giữa")) and time.time() - b["lan_cuoi"] > 45 * 60:
        open_.append("Đội dựng không ghi nhật ký hơn 45 phút (có thể treo).")
    since = (now() - dt.timedelta(hours=6)).strftime("%Y-%m-%d %H:%M")
    recent, seen = [], set()
    for r in rs:
        for ln in tail(r / "07_NHAT_KY" / "tu-sua.log", 300_000):
            if "CẢNH BÁO" in ln and ln[:16] >= since and ln[20:] not in seen:
                seen.add(ln[20:])
                recent.append(ln[:200])
    recent.sort()
    return open_, recent[-8:]


def collect(source: str = "thu", nas_up: bool | None = None) -> dict:
    t0 = time.time()
    nas_up = nas_ok() if nas_up is None else nas_up
    mode, rs = roots(nas_up)
    try:
        writer_state = json.loads((APP / "data" / "day-chuyen-trang-thai.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        writer_state = {}
    ps = procs()
    rows = report_rows(rs)
    vids = finished_videos(rs)
    good = [r for r in rows if "GỬI ĐƯỢC" in r["ket_luan"]]
    sent = [r for r in rows if r["luc"] >= ZALO_SEND_SINCE]
    h6 = (now() - dt.timedelta(hours=6)).strftime("%Y-%m-%d %H:%M")
    h24 = (now() - dt.timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
    n6 = len([r for r in rows if r["luc"] >= h6])
    n24 = len([r for r in rows if r["luc"] >= h24])
    avg = avg_build_minutes()
    building = sorted({slug_of(p) for r in rs[:1] for p in (r / "06_DU_LIEU" / "kich-ban-cho").glob("*.dang-dung")})
    tms = teams(rs, ps, writer_state)
    sync = sync_status(mode, nas_up)
    mac = disk(str(HOME))
    nas_disk = disk(str(NAS_MOUNT)) if nas_up else None
    open_, recent = alerts(rs, tms, sync, mac, nas_up)
    return {
        "luc": now().strftime("%Y-%m-%d %H:%M:%S"),
        "ts": time.time(),
        "nguon": source,
        "che_do": mode,
        "doc_duoc": [("NAS" if r == NAS else "Mac (lưu tạm)") for r in rs],
        "kich_ban": {**scripts(rs), "video_xong": len(vids)},
        "dang_dung": [build_progress(rs, s, avg) for s in building],
        "tap": {"video_xong": len(vids), "dat_chuan": len(good), "da_gui_zalo": len(sent), "tong_da_dung": len(rows),
                "toc_do_6h": round(n6 / 6, 2), "trong_24h": n24, "tb_phut_moi_tap": round(avg, 1),
                "gan_day": rows[-8:][::-1]},
        "doi": tms + [sync],
        "o_dia": {"mac": mac, "nas": nas_disk},
        "canh_bao_mo": open_,
        "canh_bao_gan_day": recent,
        "ti_le_qua_cong": pass_rate(rs),
        "mat_giay": round(time.time() - t0, 2),
    }


def write_snapshot(d: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SNAP.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, SNAP)


def fast_part(base: dict) -> dict:
    """The parts that move second by second (building episode, teams), from local files + the active root only."""
    nas_up = "NAS" in base.get("doc_duoc", [])
    mode, rs = roots(nas_up)
    if mode == "tam":
        rs = [r for r in rs if r != NAS]  # never wait on the NAS in the 1-second loop
    try:
        writer_state = json.loads((APP / "data" / "day-chuyen-trang-thai.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        writer_state = {}
    avg = base.get("tap", {}).get("tb_phut_moi_tap") or avg_build_minutes()
    building = sorted({slug_of(p) for r in rs[:1] for p in (r / "06_DU_LIEU" / "kich-ban-cho").glob("*.dang-dung")})
    tms = teams(rs, procs(), writer_state)
    sync = next((t for t in base.get("doi", []) if "role" not in t), None)
    return {"dang_dung": [build_progress(rs, s_, avg) for s_ in building], "doi": tms + ([sync] if sync else [])}


def run_timed(fn, limit: float):
    box: dict = {}
    th = threading.Thread(target=lambda: box.setdefault("v", fn()), daemon=True)
    th.start()
    th.join(limit)
    return box.get("v")


def loop_collect(slow_every: int = 15) -> None:
    """Full pass every ~15 s in the background; the fast part is refreshed and written every second."""
    state = {"slow": None, "slow_at": 0.0, "running": False}

    def slow_pass() -> None:
        try:
            d = collect("thu", nas_up=nas_ok())
            state["slow"], state["slow_at"] = d, time.time()
        except Exception as e:  # noqa: BLE001
            print(f"{now():%F %T} thu thập đầy đủ lỗi: {type(e).__name__}: {e}", flush=True)
        finally:
            state["running"] = False

    while True:
        t0 = time.time()
        if not state["running"] and t0 - state["slow_at"] >= slow_every:
            state["running"] = True
            threading.Thread(target=slow_pass, daemon=True).start()
        base = state["slow"]
        if base:
            fast = run_timed(lambda: fast_part(base), 3)
            d = {**base, **(fast or {}), "luc": now().strftime("%Y-%m-%d %H:%M:%S"), "ts": time.time(),
                 "day_du_luc": dt.datetime.fromtimestamp(state["slow_at"]).strftime("%H:%M:%S")}
            if state["running"] and t0 - state["slow_at"] > 90:
                d["cham"] = "NAS đang chậm: số liệu tổng (kịch bản, tập, ổ NAS) chưa làm mới được, phần đang dựng vẫn chạy."
            try:
                write_snapshot(d)
            except OSError as e:
                print(f"{now():%F %T} ghi trạng thái lỗi: {e}", flush=True)
        time.sleep(max(0.2, 1 - (time.time() - t0)))


# ---------------------------------------------------------------- web
_fallback = {"ts": 0.0, "d": None, "running": False}
_lock = threading.Lock()


def _fallback_collect() -> None:
    try:
        _fallback["d"] = collect("phuc-vu", nas_up=False)  # launchd cannot read the NAS anyway
    except Exception as e:  # noqa: BLE001
        _fallback["d"] = {"loi": f"{type(e).__name__}: {e}"}
    _fallback["ts"] = time.time()
    _fallback["running"] = False


def current() -> dict:
    try:
        d = json.loads(SNAP.read_text(encoding="utf-8"))
        if time.time() - d.get("ts", 0) < 60:
            return d
        stale = d
    except (OSError, ValueError):
        stale = None
    with _lock:  # collector stopped: collect here in the background (local files only), never block a request
        if time.time() - _fallback["ts"] > 5 and not _fallback.get("running"):
            _fallback["running"] = True
            threading.Thread(target=_fallback_collect, daemon=True).start()
    d = dict(_fallback["d"] or stale or {})
    d["thu_thap_dung"] = (f"Bộ thu thập không chạy (lần cuối {stale['luc']}); trang tự đọc phần trên ổ Mac."
                          if stale else "Bộ thu thập chưa chạy; trang tự đọc phần trên ổ Mac.")
    return d


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            body, ctype = PAGE.encode("utf-8"), "text/html; charset=utf-8"
        elif path == "/luong":
            self.stream()
            return
        elif path == "/trang-thai.json":
            body, ctype = json.dumps(current(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def stream(self) -> None:
        """Server-sent events: push the snapshot as soon as it changes (about once a second)."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        last, beat = None, time.time()
        try:
            self.wfile.write(b"retry: 2000\n\n")
            while True:
                d = current()
                if d.get("ts") != last:
                    last = d.get("ts")
                    self.wfile.write(b"data: " + json.dumps(d, ensure_ascii=False).encode("utf-8") + b"\n\n")
                    self.wfile.flush()
                    beat = time.time()
                elif time.time() - beat > 15:
                    self.wfile.write(b": giu ket noi\n\n")
                    self.wfile.flush()
                    beat = time.time()
                time.sleep(0.5)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    def do_POST(self):  # noqa: N802  read-only screen
        self.send_error(405)

    def log_message(self, *a):  # keep launchd logs quiet
        pass


def serve() -> None:
    host = os.environ.get("THEO_DOI_HOST", "0.0.0.0")  # anh 17/12: every machine on the office LAN can view it
    srv = ThreadingHTTPServer((host, PORT), Handler)
    print(f"{now():%F %T} trang theo dõi chạy ở http://{host}:{PORT}", flush=True)
    srv.serve_forever()


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Theo dõi kênh YTB địa danh</title>
<style>
:root{color-scheme:light;--bg:#f6f7f9;--card:#fff;--line:#e3e6eb;--fg:#1c2330;--mut:#667085;--ok:#12805c;--warn:#b54708;--bad:#c4320a;--acc:#2f5bd3}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:14px 16px;background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
h1{font-size:18px;margin:0}.sub{color:var(--mut);font-size:13px}
main{max-width:1100px;margin:0 auto;padding:14px;display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
section.wide{grid-column:1/-1}h2{font-size:15px;margin:0 0 10px}
.big{font-size:34px;font-weight:700;line-height:1}.bar{height:12px;background:#eceff3;border-radius:6px;overflow:hidden;margin:8px 0}
.bar>i{display:block;height:100%;background:var(--acc);border-radius:6px}
.row{display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-top:1px solid var(--line)}.row:first-of-type{border-top:0}
.mut{color:var(--mut)}.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:1px}
.dot.ok{background:var(--ok)}.dot.bad{background:var(--bad)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px}
.stat{background:#f8f9fb;border:1px solid var(--line);border-radius:10px;padding:10px}.stat b{display:block;font-size:22px}
ul{margin:0;padding-left:18px}li{margin:3px 0}.small{font-size:13px}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:5px 4px;border-top:1px solid var(--line)}
.banner{grid-column:1/-1;background:#fff4e5;border:1px solid #f5c58a;color:var(--warn);border-radius:10px;padding:10px 14px}
</style></head><body>
<header><h1>Kênh YTB địa danh · theo dõi hệ thống</h1><div class="sub" id="sub">Đang tải…</div></header>
<main id="app"></main>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const bar=p=>`<div class="bar"><i style="width:${Math.max(0,Math.min(100,p||0))}%"></i></div>`;
function render(d){
  const k=d.kich_ban||{},t=d.tap||{},r=d.ti_le_qua_cong||{},od=d.o_dia||{};
  let h='';
  if(d.cham) h+=`<div class="banner">${esc(d.cham)}</div>`;
  if(d.thu_thap_dung) h+=`<div class="banner">${esc(d.thu_thap_dung)}</div>`;
  const open=d.canh_bao_mo||[];
  h+=`<section class="wide" style="padding:10px 14px"><b>Cảnh báo đang mở:</b> `+(open.length?open.map(x=>`<span class="bad">${esc(x)}</span>`).join(' · '):`<span class="ok">không có, hệ thống chạy bình thường.</span>`)+`</section>`;
  h+=`<section><h2>Mục tiêu ${k.muc_tieu} kịch bản qua cổng</h2><div class="big">${k.phan_tram}%</div>${bar(k.phan_tram)}
    <div class="mut small">${k.qua_cong}/${k.muc_tieu} kịch bản đã qua cổng</div>
    <div class="stats" style="margin-top:10px"><div class="stat"><b>${k.da_viet}</b>đã viết</div><div class="stat"><b>${k.qua_cong}</b>qua cổng</div>
    <div class="stat"><b>${k.cho_dung}</b>vào hàng chờ dựng</div><div class="stat"><b>${k.cho_ra_soat}</b>đang rà hình</div>
    <div class="stat"><b>${k.video_xong??k.da_dung}</b>video đã dựng xong</div><div class="stat"><b>${k.tam_dung}</b>tạm dừng</div></div>
    ${(k.ds_cho_dung||[]).length?`<div class="small mut" style="margin-top:8px">Chờ dựng: ${esc(k.ds_cho_dung.join(', '))}</div>`:''}</section>`;
  const b=d.dang_dung||[];
  h+=`<section><h2>Tập đang dựng</h2>`+(b.length?b.map(x=>`<div><b>${esc(x.slug)}</b> · ${esc(x.buoc)}<div class="big">${x.phan_tram}%</div>${bar(x.phan_tram)}
    <div class="small">${x.cau_tong?`Câu đã dựng: <b>${x.cau_xong}/${x.cau_tong}</b> · `:''}${x.canh_tong?`cảnh ${x.canh_xong}/${x.canh_tong}`:''}</div>
    <div class="small mut">Bắt đầu ${esc(x.bat_dau_txt)} · đã chạy <b data-start="${x.bat_dau}">–</b> · dự kiến xong ${esc(x.du_kien_txt)}${x.con_lai_phut!=null?` (còn ~${x.con_lai_phut} phút)`:''} · trung bình ${x.tb_phut} phút/tập</div></div>`).join('<hr>')
    :`<div class="mut">Không có tập nào đang dựng.</div>`)+`</section>`;
  h+=`<section><h2>Tập video</h2><div class="stats"><div class="stat"><b>${t.video_xong??t.dat_chuan}</b>video thành phẩm (có mô tả đăng)</div>
    <div class="stat"><b>${t.da_gui_zalo}</b>đã gửi Zalo</div><div class="stat"><b>${t.toc_do_6h}</b>tập/giờ (6 giờ qua)</div>
    <div class="stat"><b>${t.trong_24h}</b>tập trong 24 giờ</div></div>
    <div class="small mut" style="margin-top:6px">Mỗi tập dựng trung bình ${t.tb_phut_moi_tap} phút. Video thành phẩm đếm thư mục tập có đủ video.mp4 + DANG-BAI.txt (NAS + Mac, mỗi tập một lần); bảng dưới và tốc độ tính từ khi có báo cáo tự động (${t.dat_chuan} tập đạt chuẩn); mỗi tập xong được bot tự gửi Zalo.</div>
    <table style="margin-top:8px"><tr><th>Lúc</th><th>Tập</th><th>Dài</th><th>Kết luận</th></tr>${(t.gan_day||[]).map(x=>`<tr><td>${esc(x.luc.slice(5))}</td><td>${esc(x.tap)}</td><td>${esc(x.dai)}</td><td class="${x.ket_luan.includes('GỬI ĐƯỢC')?'ok':'warn'}">${esc(x.ket_luan)}</td></tr>`).join('')}</table></section>`;
  h+=`<section><h2>Tỷ lệ máy viết qua cổng (${r.gio} giờ)</h2><div class="big">${r.phan_tram==null?'–':r.phan_tram+'%'}</div>${bar(r.phan_tram||0)}
    <div class="mut small">${r.dat}/${r.tong} bài máy tự viết qua cổng storyboard${r.tong?'':' (chưa có bài nào xong trong 24 giờ)'}</div></section>`;
  h+=`<section class="wide"><h2>Các đội</h2>${(d.doi||[]).map(x=>`<div class="row"><div><span class="dot ${x.ok?'ok':'bad'}"></span><b>${esc(x.ten)}</b>
    <div class="small mut">${esc(x.dang_lam||'')}</div></div><div style="text-align:right"><span class="${x.ok?'ok':'bad'}">${esc(x.trang_thai)}</span>
    <div class="small mut">${x.lan_cuoi_txt?('hoạt động '+esc(x.lan_cuoi_txt)):''}</div></div></div>`).join('')}</section>`;
  const dk=(n,x)=>x?`<div class="row"><div><b>${n}</b><div class="small mut">còn trống ${x.trong_gb} GB / ${x.tong_gb} GB</div></div><div class="${x.dung_pt>=93?'bad':x.dung_pt>=85?'warn':'ok'}">${x.dung_pt}% đã dùng</div></div>${bar(x.dung_pt)}`
    :`<div class="row"><b>${n}</b><span class="bad">không đọc được</span></div>`;
  h+=`<section><h2>Dung lượng ổ</h2>${dk('Ổ Mac mini',od.mac)}${dk('NAS NAS_DATA',od.nas)}</section>`;
  h+=`<section class="wide"><h2>Cảnh báo 6 giờ qua</h2>`+((d.canh_bao_gan_day||[]).length?`<ul class="small">${d.canh_bao_gan_day.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:`<div class="mut">Không có.</div>`)+`</section>`;
  $('#app').innerHTML=h;
  clock();
}
let last=null,lastAt=0;
function onData(d){last=d;lastAt=Date.now();render(d);}
function clock(){ // ticks every second between pushes
  if(!last) return;
  const age=Math.round((Date.now()-lastAt)/1000);
  const live=age<5;
  $('#sub').innerHTML=`<span class="dot ${live?'ok':'bad'}"></span>${live?'TRỰC TIẾP':'mất tín hiệu '+age+' giây'} · cập nhật ${esc((last.luc||'').slice(11))} · số liệu tổng làm mới ${esc(last.day_du_luc||'')} · dữ liệu: ${esc((last.doc_duoc||[]).join(' + '))} · chỉ xem`;
  document.querySelectorAll('[data-start]').forEach(el=>{const s=Math.max(0,Math.round(Date.now()/1000-el.dataset.start));el.textContent=`${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`});
}
async function poll(){try{const r=await fetch('trang-thai.json',{cache:'no-store'});onData(await r.json())}catch(e){}}
if(window.EventSource){const es=new EventSource('luong');es.onmessage=e=>onData(JSON.parse(e.data));es.onerror=()=>{if(Date.now()-lastAt>4000)poll()};}
else{setInterval(poll,2000)}
poll();setInterval(clock,1000);
</script></body></html>"""


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "mot"
    if cmd == "thu":
        loop_collect()
    elif cmd == "phuc-vu":
        serve()
    else:
        print(json.dumps(collect("mot"), ensure_ascii=False, indent=1))
