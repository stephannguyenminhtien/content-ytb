"""Rotation runner: build every script waiting in the NAS queue, one after another.

Queue:  06_DU_LIEU/kich-ban-cho/<NN>_<kenh>_<slug>.json   (script JSON with a "meta" block)
Done:   06_DU_LIEU/kich-ban-da-dung/
meta = {"channel": "cong-trinh", "landmark": "Panama Canal", "country": "Panama",
        "fallback": "Panama Canal locks", "slug": "kenh-dao-panama"}
Each finished episode lands in output/<kenh>/<ngày>_<slug>/ with a 720p phone copy, and a line in
07_NHAT_KY/xoay-vong.log. Stops after `--idle` minutes with an empty queue.
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import du_an  # noqa: E402
from studio.common import load_env, path_of  # noqa: E402
load_env()  # the after-build Gemini picture check needs GEMINI_API_KEY in this process too

from studio.goc import goc as _goc  # noqa: E402
NAS = _goc()


def second_track(folder: Path, meta: dict, ep_log: Path) -> int:
    """Vietnamese voice as a second audio track on the same picture + a phone copy under 20 MB."""
    code = (
        "import json,shutil\nfrom pathlib import Path\nfrom studio.common import load_env,get_channel\nload_env()\n"
        "from studio import am_thanh_phu,voice,style_v2\n"
        f"f=Path({str(folder)!r});vi=json.loads(Path({meta['vi_script']!r}).read_text(encoding='utf-8'))\n"
        "t=[b['text'] for g in vi['segments'] for b in g['beats']]\n"
        f"w=Path({str(du_an.home('_work'))!r})/'vi-{meta['slug']}'\n"
        f"r=am_thanh_phu.build_track(f/'video.mp4',f/'video_timeline.json',t,voice.voice_for(get_channel({meta['channel']!r}),'vi'),'vi',w)\n"
        "print('VI',r)\n"
        f"style_v2.phone_copy(f/'xem-thu_vi.mp4',f/'xem-tren-dien-thoai'/'{meta['slug']}-vi-gui-nhanh.mp4',max_mb=18,height=480)\n"
        "shutil.copy(Path(" + repr(meta["vi_script"]) + "),f/'kich-ban.vi.json')\nshutil.rmtree(w,ignore_errors=True)\n")
    with ep_log.open("a") as fh:
        return subprocess.call([sys.executable, "-c", code], stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT,
                               env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})


def after_build(folder: Path, meta: dict, export_ok: bool) -> None:
    """No-Claude finishing: Shorts phone copies (<20 MB), Gemini picture check, one line in BAO-CAO.md."""
    phone = folder / "xem-tren-dien-thoai"
    phone.mkdir(exist_ok=True)
    for sh in sorted((folder / "shorts").glob("short_*.mp4")):
        dst = phone / f"{meta.get('slug', folder.name)}-{sh.stem.replace('_', '-')}-dien-thoai.mp4"
        try:
            from studio.common import run_to
            run_to(["ffmpeg", "-v", "error", "-y", "-i", str(sh), "-vf", "scale=720:-2", "-c:v", "libx264", "-b:v", "2500k",
                    "-maxrate", "3000k", "-bufsize", "6000k", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"], dst)
        except Exception as e:  # noqa: BLE001
            print("short phone copy failed:", e)
    # anh 17/12: no picture re-check after the build; the storyboard review before the build is the picture gate
    pic = {"pass": True, "fit": "-", "place": "-"}
    total = 0.0
    try:
        total = float(json.loads((folder / "video_mix.json").read_text(encoding="utf-8"))["total"])
    except Exception:  # noqa: BLE001
        pass
    verdict = "GỬI ĐƯỢC" if export_ok and pic.get("pass") and total >= du_an.VIDEO_MIN_S else "CẦN XEM"
    line = (f"| {dt.datetime.now():%Y-%m-%d %H:%M} | {meta.get('landmark', '')} | {int(total // 60)}:{int(total % 60):02d} | "
            f"{'đạt' if export_ok else 'lỗi'} | {pic.get('fit')} / {pic.get('place')} | **{verdict}** | {folder} |\n")
    rep = NAS / "05_DAU_RA" / "BAO-CAO.md"
    if not rep.exists():
        rep.write_text("# Báo cáo dựng tự động\n\n| Lúc | Tập | Dài | Âm thanh | Hình khớp lời / đúng nơi | Kết luận | Thư mục |\n"
                       "|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with rep.open("a", encoding="utf-8") as fh:
        fh.write(line)
    try:
        from studio import bao_zalo
        from urllib.parse import quote
        kenh = path_of("output") / "KENH"
        rel = folder.relative_to(kenh).as_posix() if folder.is_relative_to(kenh) else folder.name
        link = f"http://your-mac.your-tailnet.ts.net:8781/{quote(rel)}/xem-tren-dien-thoai/"
        bao_zalo.gui(f"✅ Kênh YTB: xong tập {meta.get('landmark', '')} ({int(total // 60)}:{int(total % 60):02d}) · {verdict}.\n"
                     f"Video gửi ngay sau tin này để anh duyệt. Xem đủ bản (bật Tailscale): {link}")
        # anh 17/12: send the videos themselves for review (Zalo sendFile, tested with 16.7 MB parts)
        parts = sorted(phone.glob("*-en-gui-nhanh*.mp4")) or sorted(phone.glob("*-en-720p.mp4"))[:1]
        shorts = sorted(phone.glob("*short-*-dien-thoai.mp4"))
        for i, f in enumerate(parts, 1):
            bao_zalo.gui_tep(f, f"{meta.get('landmark', '')} · bản tiếng Anh {i}/{len(parts)}")
        for i, f in enumerate(shorts, 1):
            bao_zalo.gui_tep(f, f"{meta.get('landmark', '')} · Short {i}")
    except Exception:  # noqa: BLE001
        pass
    try:  # anh 17/12: clean the disk after every finished video (raw clips only; finished files stay)
        from studio import don_o
        don_o.prune_footage(f"xong tập {meta.get('landmark', folder.name)}")
        don_o.prune_work(f"xong tập {meta.get('landmark', folder.name)}")
    except Exception:  # noqa: BLE001
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idle", type=int, default=20, help="minutes to wait on an empty queue before exiting")
    args = ap.parse_args()
    q = path_of("data") / "kich-ban-cho"
    done = path_of("data") / "kich-ban-da-dung"
    q.mkdir(parents=True, exist_ok=True)
    done.mkdir(parents=True, exist_ok=True)
    log = NAS / "07_NHAT_KY" / "xoay-vong.log"
    idle_since = time.time()
    while True:
        # scripts whose footage the fetch team already downloaded go first; never wait on it (no deadlock)
        jobs = sorted(q.glob("*.json"), key=lambda j: (not j.with_suffix(".tai-xong").exists(), j.name))
        if not jobs:
            if time.time() - idle_since > args.idle * 60:
                break
            time.sleep(15)
            continue
        if (path_of("data") / "DUNG.flag").exists() or (path_of("data") / "DUNG-builder.flag").exists():
            time.sleep(60)
            continue
        # anh 17/12: music licence check BEFORE editing; no safe track → hold the queue and tell anh (once per 6 h)
        from studio import kiem_nhac
        from studio.assemble import music_on
        mbase = path_of("music") if music_on() else None  # anh 18/12: nhạc nền tắt → không giữ hàng vì kho nhạc
        if mbase and not kiem_nhac.safe_tracks(mbase):
            if time.time() - globals().get("_nhac_bao", 0) > 6 * 3600:
                globals()["_nhac_bao"] = time.time()
                n_ok, bad = kiem_nhac.report(mbase)
                with log.open("a") as fh:
                    fh.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} GIỮ hàng dựng: không có bài nhạc nào qua kiểm bản quyền ({len(bad)} bài bị chặn)\n")
                try:
                    from studio import bao_zalo
                    bao_zalo.gui("⛔ Kênh YTB: đội dựng tạm giữ hàng vì kho nhạc không có bài nào qua kiểm bản quyền "
                                 f"({len(bad)} bài Jamendo/bị cấm). Cần thêm nhạc CC0, YouTube Audio Library hoặc tự tạo "
                                 "vào 02_NHAC_NEN/<tâm trạng>/ kèm dòng ghi công trong GHI-CONG-NHAC.txt.")
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(300)
            continue
        # two builders run side by side (anh 17/12): claim a job with a lock file holding our pid
        import os as _os
        job = None
        from studio.hang_cho import gac_trung
        for j in jobs:
            lock = j.with_suffix(".dang-dung")
            if not lock.exists():  # anh 17/12: an episode already built is never built again on its own
                why = gac_trung(j)
                if why:
                    with log.open("a") as fh:
                        fh.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\tBO-TRUNG\t{j.name}: {why}\n")
                    continue
            try:
                fd = _os.open(str(lock), _os.O_CREAT | _os.O_EXCL | _os.O_WRONLY)
                _os.write(fd, str(_os.getpid()).encode())
                _os.close(fd)
                job = j
                break
            except FileExistsError:
                continue
        if job is None:
            time.sleep(30)
            continue
        meta = json.loads(job.read_text(encoding="utf-8")).get("meta", {})
        out = meta.get("out") or f"{meta['channel']}/{dt.date.today().isoformat()}_{meta['slug']}"
        t0 = time.time()
        ep_log = NAS / "07_NHAT_KY" / f"{dt.datetime.now():%Y-%m-%d_%H%M}_{meta['slug']}.log"
        with ep_log.open("w") as fh:
            rc = subprocess.call([sys.executable, str(ROOT / "tools" / "dung_v6.py"), "--script", str(job),
                                  "--channel", meta["channel"], "--out", out, "--landmark", meta["landmark"],
                                  "--country", meta.get("country", ""), "--fallback", meta["fallback"]],
                                 stdout=fh, stderr=subprocess.STDOUT, cwd=ROOT,
                                 env={**__import__("os").environ, "STUDIO_WM_FAST": "1", "STUDIO_CACHED_ONLY": "1", "PYTHONIOENCODING": "utf-8"})  # Commons files: only what the fetch team already downloaded, never wait
        if rc == 0 and meta.get("vi_script"):
            rc = second_track(path_of("output") / out, meta, ep_log)
        if rc == 0:
            sys.path.insert(0, str(ROOT / "tools"))
            from day_chuyen import export_checks
            ok, notes = export_checks(path_of("output") / out)
            (path_of("output") / out / "KIEM-TRA-XUAT.md").write_text(
                "# Kiểm tra trước khi xuất\n\n" + ("**ĐẠT**" if ok else "**CẦN XEM**") + "\n\n" + "\n".join(f"- {n}" for n in notes) + "\n",
                encoding="utf-8")
            after_build(path_of("output") / out, meta, ok)
        mins = (time.time() - t0) / 60
        tries = job.with_suffix(".lan-thu")
        n = int(tries.read_text()) if tries.exists() else 0
        if rc != 0 and n < 2:  # NAS hiccups / missing cache file: keep the script and try again (max 3 runs)
            tries.write_text(str(n + 1))
            job.with_suffix(".dang-dung").unlink(missing_ok=True)
            with log.open("a") as fh:
                fh.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\tTHU-LAI\t{mins:.1f} phút\t{path_of('output') / out}\n")
            time.sleep(120)
            continue
        tries.unlink(missing_ok=True)
        job.with_suffix(".dang-dung").unlink(missing_ok=True)
        shutil.move(str(job), done / job.name)
        if job.with_suffix(".tai-xong").exists():
            shutil.move(str(job.with_suffix(".tai-xong")), done / job.with_suffix(".tai-xong").name)
        with log.open("a") as fh:
            fh.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\t{'OK' if rc == 0 else 'LOI'}\t{mins:.1f} phút\t"
                     f"{path_of('output') / out}\n")
        print(f"{'OK' if rc == 0 else 'LOI'} {out} {mins:.1f} phút", flush=True)
        idle_since = time.time()


if __name__ == "__main__":
    main()
