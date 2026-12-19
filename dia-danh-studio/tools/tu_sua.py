"""Self-healing watchdog (anh 16/12: "tự động sửa lỗi rồi vận hành sản xuất"). No Claude needed.

Every 5 minutes it fixes the failures seen so far, and writes what it did to 07_NHAT_KY/tu-sua.log:
  1. hung network downloads: an ffmpeg/curl reading from http that has used no CPU for 10 min → killed
  2. broken cached videos (killed downloads) → deleted, so the next build downloads them again
  3. a build stuck far beyond normal (no new log line for 45 min) → killed; the builder retries it (max 3 runs)
  4. a team stopped by its safety flag for a transient cause (restart / NAS hiccup) → flag cleared after 30 min
     (disk-full and 'NAS missing' stops are NOT cleared: those need a person)
  5. a team whose service loop died → started again
  6. empty topic list → footage-first topic proposals (tools/de_xuat_de_tai.py)

  python tools/tu_sua.py            # loop forever
  python tools/tu_sua.py --mot      # one pass
"""
import argparse
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import du_an  # noqa: E402
from studio.common import load_env, path_of  # noqa: E402

NAS = du_an.NAS
LOG = NAS / "07_NHAT_KY" / "tu-sua.log"
ROLES = ("writer", "fetcher", "builder", "fixer", "xem", "bot")  # anh 17/12: 1 builder + 1 writer
_checked_cache: set[str] = set()


def say(msg: str) -> None:
    if msg.startswith("CẢNH BÁO"):
        try:
            from studio import bao_zalo
            bao_zalo.gui("⚠️ Kênh YTB: " + msg)
        except Exception:  # noqa: BLE001
            pass
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    try:
        from studio.goc import goc
        with (goc() / "07_NHAT_KY" / "tu-sua.log").open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def procs() -> list[dict]:
    out = subprocess.run(["ps", "-axo", "pid=,etime=,time=,command="], capture_output=True, text=True).stdout
    res = []
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4:
            res.append({"pid": int(parts[0]), "etime": parts[1], "cpu": parts[2], "cmd": parts[3]})
    return res


def secs(t: str) -> int:
    """ps etime/time: [[dd-]hh:]mm:ss(.xx) → seconds."""
    days = 0
    if "-" in t:
        d, t = t.split("-", 1)
        days = int(d)
    nums = [float(x) for x in t.split(":")]
    while len(nums) < 3:
        nums.insert(0, 0)
    return int(days * 86400 + nums[0] * 3600 + nums[1] * 60 + nums[2])


def fix_hung_downloads(ps: list[dict]) -> None:
    for p in ps:
        c = p["cmd"]
        prog = c.split()[0].rsplit("/", 1)[-1] if c.split() else ""
        if prog in ("ffmpeg", "curl") and "http" in c and secs(p["etime"]) > 600 and secs(p["cpu"]) <= 15:
            os.kill(p["pid"], signal.SIGKILL)  # SIGTERM is ignored while ffmpeg blocks on a dead socket
            say(f"Gỡ lệnh tải treo {secs(p['etime']) // 60} phút (pid {p['pid']}): {c[:90]}")


def fix_broken_cache() -> None:
    d = path_of("data") / "cache" / "footage" / "wmvideo"
    for f in d.glob("*.mp4"):
        if ".part" in f.name or f.name in _checked_cache:
            continue
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                           capture_output=True, text=True)
        if r.returncode != 0 or not r.stdout.strip():
            f.unlink(missing_ok=True)
            say(f"Xóa video hỏng trong bộ đệm: {f.name}")
        else:
            _checked_cache.add(f.name)
    for f in d.glob("*.part.mp4"):  # leftovers of killed downloads
        if time.time() - f.stat().st_mtime > 3600:
            f.unlink(missing_ok=True)


def fix_stuck_build(ps: list[dict], state: dict | None = None) -> None:
    """A build is stuck only if its log is quiet for 45 min AND the machine did no rendering work since the last
    pass (total CPU of ffmpeg/python build processes unchanged). 16–17/12 the old rule killed Eiffel and Fuji while
    they were silently rendering for an hour."""
    state = state if state is not None else {}
    builds = [p for p in ps if "tools/dung_v6.py" in p["cmd"]]
    if not builds:
        state.pop("build_cpu", None)
        return
    logs = sorted((NAS / "07_NHAT_KY").glob("2026-*_*.log"), key=lambda x: x.stat().st_mtime)
    if not logs:
        return
    idle = time.time() - logs[-1].stat().st_mtime
    rendering = any(p["cmd"].split()[0].endswith("ffmpeg") and "http" not in p["cmd"] for p in ps if p["cmd"].split())
    work = sum(secs(p["cpu"]) for p in builds)  # the build's own python process: grows while it encodes or speaks
    last = state.get("build_cpu")
    state["build_cpu"] = work
    if idle > 45 * 60 and not rendering and last is not None and work <= last + 1:
        for p in builds:
            os.kill(p["pid"], signal.SIGTERM)
        say(f"Tập đang dựng đứng yên {int(idle // 60)} phút và không còn xử lý gì (nhật ký {logs[-1].name}): dừng để máy dựng thử lại")


def fix_flags() -> None:
    data = path_of("data")
    for lock in (data / "kich-ban-cho").glob("*.dang-dung"):  # builder died: free its job
        try:
            os.kill(int(lock.read_text().strip() or 0), 0)
        except (OSError, ValueError):
            lock.unlink(missing_ok=True)
            say(f"Mở khóa tập {lock.stem}: máy dựng giữ nó đã dừng")
    for role in ROLES:
        f = data / f"DUNG-{role}.flag"
        if f.exists() and time.time() - f.stat().st_mtime > 1800:
            why = f.read_text(encoding="utf-8", errors="ignore")
            if "anh tạm dừng" in why:  # anh's own stop from Zalo stays until he sends 'chạy đội …'
                continue
            f.unlink()
            say(f"Bỏ cờ dừng an toàn của {role} sau 30 phút (lý do cũ: {why.strip()[:120]}); đội chạy lại, lỗi lặp lại sẽ tự dừng tiếp")


def fix_services(ps: list[dict]) -> None:
    for role in ROLES:
        if not any(f"tools/dich_vu.sh {role}" in p["cmd"] for p in ps):
            subprocess.Popen(["/bin/bash", str(ROOT / "tools" / "dich_vu.sh"), role], cwd=ROOT, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            say(f"CẢNH BÁO: đội {role} bị dừng, đã tự khởi động lại")


def fix_topics(state: dict) -> None:
    f = path_of("data") / "de-tai.json"
    topics = json.loads(f.read_text(encoding="utf-8"))
    stale = 0
    for t in topics:  # a writer that died keeps its claim: give the topic back
        st = str(t.get("trang_thai") or "")
        if st.startswith("dang-viet-"):
            try:
                os.kill(int(st.rsplit("-", 1)[1]), 0)
            except (OSError, ValueError):
                t["trang_thai"] = "cho"
                stale += 1
    if stale:
        f.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
        say(f"Trả lại {stale} đề tài do đội viết bị dừng giữa chừng")
    waiting = sum(1 for t in topics if t.get("trang_thai") in (None, "", "cho"))
    if waiting >= 10:  # anh 17/12: always keep at least 10 topics waiting for the writer
        return
    if (path_of("data") / "DUNG-writer.flag").exists():  # anh 17/12: writer paused, no new topics either
        return
    pid = state.get("propose_pid")
    if pid:
        try:
            os.kill(pid, 0)
            return  # a proposal run is still going
        except OSError:
            state["propose_pid"] = None
            say(f"Đề xuất đề tài xong: hàng đề tài chờ viết còn {waiting}")
    if time.time() - state.get("last_propose", 0) < 3600:  # free quota (Gemini, then the local model): hourly at most
        return
    state["last_propose"] = time.time()
    out = open(du_an.home("logs") / "de-xuat-tu-dong.out", "a")
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "de_xuat_de_tai.py"), "--moi-kenh", "2"], cwd=ROOT,
                            stdout=out, stderr=subprocess.STDOUT, start_new_session=True,
                            env={**os.environ, "AI_LOCAL": os.environ.get("AI_LOCAL", "1")})  # anh 17/12: đề xuất bằng mô hình local
    state["propose_pid"] = proc.pid
    say(f"Hàng đề tài chờ viết chỉ còn {waiting} (cần ≥ 10): máy tự đề xuất đề tài mới đủ cảnh thật")


def ti_le_qua_cong(hours: int = 24) -> tuple[int, int]:
    """Auto-writer pass rate over the last hours, read from its log: (passed, finished topics)."""
    from studio.goc import goc
    since = (dt.datetime.now() - dt.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    ok = bad = 0
    try:
        for line in (goc() / "07_NHAT_KY" / "day-chuyen.log").read_text(encoding="utf-8").splitlines()[-4000:]:
            if line[:16] < since:
                continue
            if "đạt storyboard → đã vào hàng chờ" in line:
                ok += 1
            elif "KHÔNG ĐẠT sau 3 vòng" in line:
                bad += 1
    except OSError:
        pass
    return ok, ok + bad


GOI_Y = [  # safe exception step: known error pattern → suggestion for a human; nothing is changed automatically
    ("Operation timed out", "Đọc ghi ổ bị treo (thường do NAS chập chờn). Kiểm tra mạng tới NAS."),
    ("Permission denied: '/Volumes", "Đường dẫn còn trỏ vào NAS khi NAS chưa gắn. Cần sửa mã để dùng kho tạm."),
    ("429", "Gemini hết lượt miễn phí; máy đã tự chuyển sang mô hình cục bộ."),
    ("No space left", "Ổ đầy: cần dọn tệp tạm hoặc chuyển kho."),
    ("Address already in use", "Một đội bị khởi động 2 lần; vô hại nếu trang vẫn mở."),
    ("KeyError", "Lỗi mã (thiếu trường dữ liệu): cần Claude xem."),
    ("Traceback", "Lỗi chưa biết: cần Claude xem nhật ký."),
]


def ghi_goi_y(state: dict) -> str:
    """Read the service logs of the last hour and write suggestions to 07_NHAT_KY/goi-y-sua.md (read-only step)."""
    if time.time() - state.get("goi_y_at", 0) < 3600:
        return state.get("goi_y_top", "")
    state["goi_y_at"] = time.time()
    from collections import Counter
    from studio.goc import goc
    seen = Counter()
    for f in (du_an.home("logs")).glob("*.out"):
        if time.time() - f.stat().st_mtime > 3600:
            continue
        try:
            tail = f.read_text(encoding="utf-8", errors="ignore").splitlines()[-300:]
        except OSError:
            continue
        for line in tail:
            for pat, _ in GOI_Y:
                if pat in line:
                    seen[(f.stem, pat)] += 1
                    break
    rows = [f"| {role} | {pat} | {n} | {dict(GOI_Y)[pat]} |" for (role, pat), n in seen.most_common(15)]
    text = (f"# Gợi ý sửa lỗi tự động ({dt.datetime.now():%Y-%m-%d %H:%M})\n\nChỉ đọc nhật ký 1 giờ qua, "
            f"không tự sửa mã hay xoá dữ liệu.\n\n| Đội | Dấu hiệu | Số lần | Gợi ý |\n|---|---|---|---|\n"
            + ("\n".join(rows) if rows else "| - | không có lỗi | 0 | - |") + "\n")
    try:
        (goc() / "07_NHAT_KY" / "goi-y-sua.md").write_text(text, encoding="utf-8")
    except OSError:
        pass
    top = [(r, p, n) for (r, p), n in seen.most_common() if p not in ("429", "Address already in use")]
    state["goi_y_top"] = f"{top[0][0]}: {dict(GOI_Y)[top[0][1]]} ({top[0][2]} lần)" if top else ""
    return state["goi_y_top"]


def alert_once(state: dict, key: str, msg: str, every: int = 3600) -> None:
    """One 'CẢNH BÁO' line per problem per hour: Claude watches tu-sua.log and relays these to anh at once."""
    last = state.setdefault("alerts", {}).get(key, 0)
    if time.time() - last >= every:
        state["alerts"][key] = time.time()
        say("CẢNH BÁO: " + msg)


def watch_problems(state: dict) -> None:
    data = path_of("data")
    q = list((data / "kich-ban-cho").glob("*.json")) + list((data / "kich-ban-ra-soat").glob("*.json"))
    building = any("tools/dung_v6.py" in p["cmd"] for p in procs())
    if not q and not building:
        state.setdefault("empty_since", time.time())
        if time.time() - state["empty_since"] > 1800:
            alert_once(state, "empty", "hàng dựng trống hơn 30 phút, máy dựng đang ngồi không")
    else:
        state.pop("empty_since", None)
    wlog = NAS / "07_NHAT_KY" / "day-chuyen.log"
    try:
        tail = wlog.read_text(encoding="utf-8", errors="ignore")[-3000:]
        if "Gemini chưa dùng được" in tail.splitlines()[-1] if tail.strip() else False:
            alert_once(state, "gemini", "Gemini hết lượt miễn phí, đội viết đang chờ (Claude viết thay theo phương án B)")
    except OSError:
        pass
    blog = NAS / "07_NHAT_KY" / "xoay-vong.log"
    try:
        lines = blog.read_text(encoding="utf-8", errors="ignore").splitlines()
        n = len(lines)
        if "blog_n" in state and n > state["blog_n"]:
            for ln in lines[state["blog_n"]:]:
                if "\tLOI\t" in ln or "\tTHU-LAI\t" in ln:
                    say("CẢNH BÁO: tập dựng lỗi, máy tự thử lại: " + ln.split("\t")[-1].rsplit("/", 1)[-1])
        state["blog_n"] = n
    except OSError:
        pass
    free = shutil.disk_usage(Path.home()).free / 1e9
    if free < 20:
        alert_once(state, "disk", f"ổ Mac còn {free:.0f} GB; dưới 12 GB các đội sẽ tự dừng")


def nas_ok() -> bool:
    """NAS check that cannot hang: a stale SMB mount blocks Python's stat, so test it in a subprocess with a timeout."""
    try:
        return subprocess.run(["/bin/test", "-d", str(NAS / "07_NHAT_KY")], timeout=40).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def zalo_once(state: dict, key: str, msg: str, every: int = 3600) -> None:
    sent = state.setdefault("zalo_sent", {})
    if time.time() - sent.get(key, 0) >= every:
        sent[key] = time.time()
        try:
            from studio import bao_zalo
            bao_zalo.gui(msg)
        except Exception:  # noqa: BLE001
            pass


def bao_cao_dinh_ky(state: dict, every: int = 3 * 3600) -> None:
    """anh 17/12: run with zero Claude and report results on Zalo every 3 hours (built episodes, queues, errors, disk)."""
    now = time.time()
    if not state.get("bc_last"):
        state["bc_last"] = now - every  # first report one pass after start
    if now - state["bc_last"] < every:
        return
    since = dt.datetime.fromtimestamp(state["bc_last"])
    state["bc_last"] = now
    from studio.goc import goc
    root = goc()
    done, other = [], 0
    try:
        for line in (root / "05_DAU_RA" / "BAO-CAO.md").read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.split("|")]
            if len(cells) < 7 or not cells[1][:4].isdigit():
                continue
            try:
                t = dt.datetime.strptime(cells[1], "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            if t >= since:
                if "GỬI ĐƯỢC" in cells[6]:
                    done.append(f"{cells[2]} ({cells[3]})")
                else:
                    other += 1
    except OSError:
        pass
    data = path_of("data")
    q = lambda d: len(list((data / d).glob("*.json"))) if (data / d).exists() else 0  # noqa: E731
    errs = 0
    try:
        for line in (root / "07_NHAT_KY" / "tu-sua.log").read_text(encoding="utf-8").splitlines()[-400:]:
            if "CẢNH BÁO" in line and line[:16] >= since.strftime("%Y-%m-%d %H:%M"):
                errs += 1
    except OSError:
        pass
    free = shutil.disk_usage(str(Path.home())).free / 1e9
    ok, tot = ti_le_qua_cong(24)
    topics_wait = 0
    try:
        topics_wait = sum(1 for t in json.loads((data / "de-tai.json").read_text(encoding="utf-8"))
                          if t.get("trang_thai") in (None, "", "cho"))
    except (OSError, ValueError):
        pass
    goi_y = ghi_goi_y(state)
    msg = (f"BÁO CÁO 3 GIỜ ({since:%H:%M}–{dt.datetime.now():%H:%M})\n"
           f"Tập đạt: {len(done)}" + (": " + ", ".join(done) if done else "") + "\n"
           + (f"Tập dựng xong nhưng chưa đạt: {other}\n" if other else "")
           + f"Hàng chờ: {q('kich-ban-ra-soat')} đang rà hình, {q('kich-ban-cho')} chờ dựng, "
           f"{q('kich-ban-tam-dung')} tạm dừng\n"
           f"Máy viết tự động 24 giờ: {ok}/{tot} bài qua cổng" + (f" ({ok * 100 // tot}%)" if tot else "") + "\n"
           f"Đề tài chờ viết: {topics_wait}\n"
           + (f"Lỗi cần xem: {goi_y}\n" if goi_y else "")
           + f"Cảnh báo trong 3 giờ: {errs}\nỔ đĩa còn trống: {free:.0f} GB"
           + (" (SẮP ĐẦY)" if free < 25 else ""))
    zalo_once(state, "bao-cao-3-gio", msg, every=60)
    say(f"đã gửi báo cáo 3 giờ: {len(done)} tập đạt")


def che_do_tam(state: dict) -> None:
    """anh 17/12: NAS down → keep producing on the Mac's own disk; NAS back → push everything up, then switch back."""
    from studio import goc as G
    data, out = ROOT / "data", ROOT / "output"
    local_mode = str(Path(os.readlink(data))).startswith(str(G.LOCAL))
    if not G.nas_ok():
        if local_mode:
            return
        # anh 17/12 18:33: data lives on the NAS only. NAS down → report and WAIT for anh's choice; never move to the Mac
        # on our own. Anh approves the Mac stand-in by creating ~/DIA_DANH_STUDIO/DUYET-LUU-TAM-MAC (one-time, removed on use).
        duyet = du_an.home("DUYET-LUU-TAM-MAC")
        if not duyet.exists():
            zalo_once(state, "tam-hoi", "⛔ Kênh YTB: NAS đang lỗi, các đội đứng chờ NAS (KHÔNG tự chuyển sang Mac). "
                                        "Anh chọn: 1) vẫn chờ NAS, không cần làm gì; 2) cho lưu tạm trên Mac mini thì báo Claude "
                                        "tạo cờ DUYET-LUU-TAM-MAC.", every=1800)
            say("CẢNH BÁO: NAS lỗi, đứng chờ anh duyệt (không tự chuyển sang Mac)")
            return
        duyet.unlink(missing_ok=True)
        for d in G.SUBDIRS:
            (G.LOCAL / d).mkdir(parents=True, exist_ok=True)
        ld = G.LOCAL / "06_DU_LIEU"
        if not (ld / "de-tai.json").exists():
            (ld / "de-tai.json").write_text("[]", encoding="utf-8")  # the fixer proposes topics with enough footage
        (ld / "kich-ban-ra-soat").mkdir(exist_ok=True)
        for f, link in ((data, ld), (out, G.LOCAL / "05_DAU_RA")):
            f.unlink()
            f.symlink_to(link)
        for pat in ("tools/xoay_vong.py", "tools/tai_canh.py", "tools/day_chuyen.py", "tools/bot_zalo.py", "tools/dung_v6.py"):
            subprocess.run(["pkill", "-f", pat])
        zalo_once(state, "tam", "⚠️ Kênh YTB: NAS đang lỗi, máy chuyển sang lưu tạm trên ổ Mac mini và vẫn chạy tiếp. "
                                "Khi NAS về, máy tự đẩy hết lên NAS.", every=1)
        say("CẢNH BÁO: NAS lỗi, chuyển sang chế độ lưu tạm trên Mac")
        return
    if not local_mode and not G.LOCAL.exists():
        return
    # 17/12 fix: teams kept writing to the Mac while it copied, so the copy never caught up (3 runs, 2 h each).
    # Now: 1) bulk copy while teams run  2) point data/output at the NAS so nothing new lands on the Mac
    # 3) catch-up copy  4) check every file by name and size  5) delete the Mac copy (anh approved 17/12).
    log_f = du_an.home("logs") / "dong-bo-nas.log"
    proc = state.get("sync_proc")
    if proc is not None and proc.poll() is None:
        return  # still copying
    if proc is None:
        state["sync_proc"] = subprocess.Popen(
            ["rsync", "-a", "--update", "--bwlimit=30000", "--exclude", "05_DAU_RA/BAO-CAO.md", f"{G.LOCAL}/", f"{G.NAS}/"],
            stdout=subprocess.DEVNULL, stderr=log_f.open("a"))
        say("NAS đã về: " + ("bắt đầu chép kho tạm lên NAS (chạy nền)" if local_mode else "chép nốt phần còn lại lên NAS"))
        return
    state["sync_proc"] = None
    if local_mode:  # bulk copy done: from now on every team writes straight to the NAS
        for f, link in ((data, G.NAS / "06_DU_LIEU"), (out, G.NAS / "05_DAU_RA")):
            f.unlink()
            f.symlink_to(link)
        for pat in ("tools/xoay_vong.py", "tools/tai_canh.py", "tools/day_chuyen.py", "tools/bot_zalo.py"):
            subprocess.run(["pkill", "-f", pat])
        say("Đã trỏ dữ liệu và thành phẩm sang NAS; các đội ghi thẳng lên NAS, máy chép nốt phần còn lại")
        return
    # catch-up copy done: merge the build log rows, then check every file
    loc, nas = G.LOCAL / "05_DAU_RA/BAO-CAO.md", G.NAS / "05_DAU_RA/BAO-CAO.md"
    try:
        if loc.exists():
            a1 = loc.read_text(encoding="utf-8").splitlines()
            b1 = nas.read_text(encoding="utf-8").splitlines() if nas.exists() else []
            head = [x for x in (b1 or a1) if not x.startswith("| 20")]
            rows = sorted({x for x in a1 + b1 if x.startswith("| 20")})
            nas.write_text("\n".join(head + rows) + "\n", encoding="utf-8")
    except OSError:
        return

    def _not_on_nas(p):  # same size on the NAS, or the NAS copy is newer (rsync --update kept it)
        q = G.NAS / p.relative_to(G.LOCAL)
        try:
            x, y = p.stat(), q.stat()
        except OSError:
            return True
        return x.st_size != y.st_size and y.st_mtime < x.st_mtime
    files = [p for p in G.LOCAL.rglob("*") if p.is_file()]
    missing = [p for p in files if _not_on_nas(p)]
    if missing:
        say(f"Chép nốt lên NAS còn {len(missing)} tệp chưa khớp (vd {missing[0].relative_to(G.LOCAL)}), thử lại")
        return
    # anh 17/12 18:43: deleting the Mac copy needs anh's own separate approval → flag ~/DIA_DANH_STUDIO/DUYET-XOA-TAM-MAC
    duyet_xoa = du_an.home("DUYET-XOA-TAM-MAC")
    if not duyet_xoa.exists():
        say(f"Đã kiểm đủ {len(files)} tệp trên NAS; giữ kho tạm trên Mac, chờ anh duyệt xoá")
        zalo_once(state, "synced", f"✅ Kênh YTB: đã chép đủ {len(files)} tệp lưu tạm lên NAS (kiểm tên và dung lượng). "
                                   "Bản tạm trên Mac vẫn giữ, chờ anh duyệt xoá.", every=1440)
        return
    shutil.rmtree(G.LOCAL, ignore_errors=True)
    duyet_xoa.unlink(missing_ok=True)
    say(f"Đã kiểm đủ {len(files)} tệp trên NAS, anh đã duyệt, đã xoá kho tạm trên Mac")
    zalo_once(state, "synced-xoa", f"✅ Kênh YTB: anh đã duyệt, đã xoá bản tạm trên Mac ({len(files)} tệp đã có trên NAS).", every=1)


def one_pass(state: dict) -> None:
    try:
        che_do_tam(state)
    except Exception as e:  # noqa: BLE001
        print("che do tam loi:", e, flush=True)
    if not nas_ok():
        # NAS dropped: logs live on the NAS, so the alert goes straight to Zalo (token is on the Mac's own disk)
        zalo_once(state, "nas", "⚠️ Kênh YTB: NAS NAS_DATA bị ngắt khỏi Mac mini, các đội tạm nghỉ. Máy đang tự gắn lại.")
        for url in ("smb://USER@NAS.local/NAS_DATA", "smb://USER@NAS_IP/NAS_DATA"):  # name, then LAN IP
            try:
                subprocess.run(["osascript", "-e", f'mount volume "{url}"'], capture_output=True, text=True, timeout=45)
            except subprocess.TimeoutExpired:
                pass
            if nas_ok():
                break
        time.sleep(5)
        if not nas_ok():
            zalo_once(state, "nas2", "⚠️ Kênh YTB: chưa tự gắn lại được NAS (có thể Mac đang hiện hộp thoại đăng nhập NAS). "
                                      "Anh mở Finder trên Mac mini, bấm NAS_DATA ở mục Mạng để gắn lại. Trong lúc chờ, máy vẫn "
                                      "đứng chờ NAS, không tự lưu sang Mac.", every=1800)
        state.get("zalo_sent", {}).pop("nas", None)
        if time.time() - state.get("nas_said", 0) > 3600:  # flapping NAS: tell anh at most once an hour
            state["nas_said"] = time.time()
            say("CẢNH BÁO: NAS bị ngắt, đã tự gắn lại ổ NAS_DATA")
    for step in (lambda: fix_hung_downloads(procs()), fix_broken_cache, lambda: fix_stuck_build(procs(), state), fix_flags,
                 lambda: fix_services(procs()), lambda: fix_topics(state), lambda: watch_problems(state)):
        try:
            step()
        except Exception as e:  # noqa: BLE001
            say(f"Tự sửa: một bước lỗi ({type(e).__name__}: {str(e)[:150]})")


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mot", action="store_true")
    a = ap.parse_args()
    state: dict = {}
    while True:
        one_pass(state)
        try:  # anh 17/12: one intake for every finished script; check, de-duplicate, queue, one Zalo per batch
            inbox = path_of("data") / "kich-ban-nap"
            if any(p for p in inbox.glob("*.json") if not p.name.endswith(".vi.json")):
                sys.path.insert(0, str(ROOT / "tools"))
                import lenh_zalo
                msg = lenh_zalo.nap()
                d0 = path_of("data")
                total = len({(json.loads(p.read_text(encoding="utf-8")).get("meta") or {}).get("slug")
                             for qn in ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-da-dung")
                             for p in (d0 / qn).glob("*.json")})
                zalo_once(state, f"nap-{time.time()}", f"{msg}\nTổng kịch bản đạt: {total}/100", every=0)
                say("Nhận kịch bản: " + msg.splitlines()[1] if len(msg.splitlines()) > 1 else msg[:120])
        except Exception as e:  # noqa: BLE001
            say(f"nhận kịch bản lỗi: {e}")
        try:  # disk under 15 GB: clean raw clips harder right away (finished videos are never touched)
            from studio import don_o
            from studio.goc import LOCAL
            local_mode = str(path_of("data").resolve()).startswith(str(LOCAL))
            if don_o.free_gb() < 15 or local_mode:
                freed = don_o.prune_footage("ổ dưới 15 GB" if not local_mode else "chế độ lưu tạm (giới hạn 15 GB)")
                freed += don_o.prune_work("ổ dưới 15 GB")
                if freed:
                    say(f"Đã xoá clip thô cũ, giải phóng {freed / 1e9:.1f} GB")
            if local_mode and LOCAL.exists():
                used = sum(p.stat().st_size for p in LOCAL.rglob("*") if p.is_file()) / 1e9
                if used > 15:
                    alert_once(state, "tam-15", f"kho lưu tạm trên Mac đã {used:.0f} GB (giới hạn 15 GB) "
                                                f"trong lúc chờ NAS", every=3 * 3600)
        except Exception as e:  # noqa: BLE001
            say(f"dọn ổ lỗi: {e}")
        try:  # anh 17/12: daily check of the standard NAS tree (config/cay-thu-muc.yaml); nothing is moved or deleted
            if time.time() - state.get("cay_at", 0) > 24 * 3600:
                from studio import cay
                from studio.goc import NAS, nas_ok
                if nas_ok():
                    state["cay_at"] = time.time()
                    made = cay.ensure_tree(NAS)
                    cay.describe(NAS)
                    skip = set()
                    lst = NAS / "07_NHAT_KY" / "cho-xoa-ban-goc.txt"
                    if lst.exists():
                        skip = {x.strip() for x in lst.read_text(encoding="utf-8").splitlines() if x.strip()}
                    bad = [b for b in cay.check(NAS) if b not in skip]
                    if made:
                        say(f"Cây thư mục: đã tạo nhánh thiếu {', '.join(made)}")
                    if bad:
                        alert_once(state, "cay", f"{len(bad)} tệp/thư mục trên NAS sai chỗ hoặc sai tên: "
                                                 f"{', '.join(bad[:5])}", every=20 * 3600)
        except Exception as e:  # noqa: BLE001
            say(f"kiểm cây thư mục lỗi: {e}")
        try:  # anh 17/12: daily music licence check, Zalo when a track breaks the rules or nothing is safe
            from studio.assemble import music_on
            if music_on() and time.time() - state.get("nhac_at", 0) > 24 * 3600:
                state["nhac_at"] = time.time()
                from studio import kiem_nhac
                n_ok, bad = kiem_nhac.report(path_of("music"))
                say(f"Kiểm nhạc hằng ngày: {n_ok} bài an toàn, {len(bad)} bài bị chặn")
                if bad or not n_ok:
                    zalo_once(state, "nhac", f"🎵 Kênh YTB kiểm nhạc: {n_ok} bài an toàn, {len(bad)} bài bị chặn "
                                             f"(máy không dùng): {'; '.join(bad[:4])}", every=20 * 3600)
        except Exception as e:  # noqa: BLE001
            say(f"kiểm nhạc lỗi: {e}")
        try:
            ghi_goi_y(state)
            ok, tot = ti_le_qua_cong(24)
            if tot >= 4 and ok * 100 < 30 * tot:
                alert_once(state, "ti-le", f"máy viết tự động chỉ {ok}/{tot} bài qua cổng trong 24 giờ "
                                           f"(dưới 30%)", every=6 * 3600)
        except Exception as e:  # noqa: BLE001
            say(f"theo dõi tỷ lệ/gợi ý lỗi: {e}")
        try:
            bao_cao_dinh_ky(state)
        except Exception as e:  # noqa: BLE001
            say(f"báo cáo định kỳ lỗi: {e}")
        if a.mot:
            return
        time.sleep(300)


if __name__ == "__main__":
    main()
