#!/usr/bin/env python3
"""Daily channel report to anh via Zalo.

Reads the local app (127.0.0.1:3456) for every channel workspace: channel totals,
28-day numbers, review queue and schedule. Adds per-day numbers and the best video
from so-lieu-youtube.js (read-only YouTube Analytics). Sends one short Vietnamese
message through the old system's studio/bao_zalo.py (imported, not modified).
No Zalo token -> nothing is sent, silently, as the old system does.

  bao-cao-kenh.py         build and send
  bao-cao-kenh.py --thu   build and print only, send nothing
"""
import subprocess as _sp, sys as _sys, pathlib as _pl  # cổng khoá: thiếu khoá thì dừng
_r = _sp.run([_sys.executable, "-m", "studio.kiem_khoa"], cwd=_pl.Path(__file__).resolve().parents[2] / "dia-danh-studio")
if _r.returncode: raise SystemExit(78)
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD_SYSTEM = Path.home() / "DIA_DANH_STUDIO" / "he-thong-loi-kenh-ytb" / "dia-danh-studio"
BASE = "http://127.0.0.1:3456"
NODE = str(Path.home() / "opt" / "node" / "bin" / "node")


def get(path: str, workspace: str | None = None, timeout: int = 60):
    req = urllib.request.Request(BASE + path)
    if workspace:
        req.add_header("x-workspace-id", workspace)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def n(x) -> str:
    if x is None:
        return "?"
    if isinstance(x, float) and not x.is_integer():
        return f"{x:,.1f}".replace(",", ".")
    return f"{int(x):,}".replace(",", ".")


def dmy(s: str) -> str:
    return datetime.strptime(s, "%Y-%m-%d").strftime("%d/%m")


def youtube_extra() -> dict:
    try:
        out = subprocess.run([NODE, str(HERE / "so-lieu-youtube.js")], capture_output=True, text=True, timeout=120)
        return json.loads(out.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:200]}


def build() -> str:
    lines = [f"📊 Báo cáo kênh YTB — {datetime.now():%d/%m/%Y}"]
    errors: list[str] = []
    try:
        get("/health", timeout=10)
    except Exception:  # noqa: BLE001
        return lines[0] + "\n⚠️ App kênh (127.0.0.1:3456) không chạy, không lấy được số liệu."

    try:
        workspaces = get("/api/workspaces").get("workspaces") or [{"id": "default"}]
    except Exception as e:  # noqa: BLE001
        workspaces, _ = [{"id": "default"}], errors.append(f"danh sách kênh: {e}")

    extra = youtube_extra()
    globals()["_YX"] = extra
    for ws in workspaces:
        wid = ws.get("id", "default")
        try:
            snap = get("/api/analytics/channel?refresh=1", wid).get("result") or {}
        except Exception as e:  # noqa: BLE001
            snap = {}
            errors.append(f"số liệu kênh ({wid}): {e}")
        ch = snap.get("channel") or {}
        lines.append("")
        lines.append(f"📺 {ch.get('title') or ws.get('name') or wid}")
        if ch:
            subs = "ẩn" if ch.get("subscribersHidden") else n(ch.get("subscribers"))
            lines.append(f"Tổng: {n(ch.get('views'))} lượt xem · {subs} đăng ký · {n(ch.get('videos'))} video")
        elif snap.get("reason"):
            errors.append(f"{wid}: {snap['reason']}")

        # Per-day and best video come from the default channel's sign-in only.
        if wid == "default" and extra.get("ok"):
            days = [d for d in extra.get("days", [])]
            if days:
                last = days[-1]
                lines.append(f"Ngày {dmy(last['date'])}: {n(last['views'])} lượt xem · "
                             f"{n(last['watchHours'])} giờ xem · {last['netSubscribers']:+d} đăng ký")
            else:
                lines.append("Theo ngày: YouTube chưa có số liệu.")
        elif wid == "default" and not extra.get("ok"):
            errors.append(f"số liệu theo ngày: {extra.get('error')}")

        rec = snap.get("recent") or {}
        if rec.get("available"):
            lines.append(f"28 ngày ({dmy(rec['startDate'])}–{dmy(rec['endDate'])}): {n(rec.get('views'))} lượt xem · "
                         f"{n(rec.get('watchHours'))} giờ xem · {rec.get('netSubscribers', 0):+d} đăng ký")
        elif rec.get("reason"):
            errors.append(f"28 ngày: {rec['reason']}")

        if wid == "default" and extra.get("topVideo"):
            t = extra["topVideo"]
            lines.append(f"Video tốt nhất 28 ngày: \"{t['title'][:70]}\" — {n(t['views'])} lượt xem")

        m = ws.get("metrics") or {}
        gates = ws.get("gates") or {}
        try:
            sched = get("/schedule", wid)
        except Exception:  # noqa: BLE001
            sched = []
        lines.append(f"Chờ duyệt: {n(m.get('needsReview', 0))} · Đã hẹn đăng: {n(len(sched) if isinstance(sched, list) else m.get('scheduled', 0))}"
                     f" · Tự động: {'đang tắt' if gates.get('automationPaused') else 'ĐANG BẬT'}")

    # Auto-post status (tu-dang-kenh.py): what went up yesterday, what is ready next.
    try:
        from datetime import timedelta
        posted = json.loads((HERE / "da-dang.json").read_text()) if (HERE / "da-dang.json").exists() else []
        hom_qua = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        up = [p for p in posted if p.get("at", "").startswith(hom_qua) and p.get("url")]
        lines.append("")
        lines.append("Đã đăng hôm qua: " + ("; ".join(f"{p['title']} {p['url']}" for p in up) if up else "không có"))
        sys.path.insert(0, str(HERE))
        import importlib.util
        spec = importlib.util.spec_from_file_location("tu_dang", HERE / "tu-dang-kenh.py")
        tu_dang = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tu_dang)
        _, longs, shorts = tu_dang.inventory()
        lines.append(f"Còn sẵn sàng: {len(longs)} video dài, {len(shorts)} short")
    except Exception as e:  # noqa: BLE001
        errors.append(f"tự đăng: {str(e)[:120]}")

    # 19/12 anh: báo thêm kết quả các video mới đăng + việc bất thường trong 24 giờ
    try:
        vids = (globals().get("_YX") or {}).get("videos") or []
        moi = [v for v in vids if v.get("publishedAt") and
               (datetime.now() - datetime.strptime(v["publishedAt"], "%Y-%m-%d")).days <= 7]
        if moi:
            lines.append("")
            lines.append("Video 7 ngày qua:")
            for v in moi[:6]:
                canh = " ⚠️bị chặn vùng" if v.get("regionBlocked") else ""
                lines.append(f"• {v['title'][:60]}: {n(v['views'])} xem · {n(v['likes'])} thích · {n(v['comments'])} bình luận{canh}")
    except Exception as e:  # noqa: BLE001
        errors.append(f"video mới: {str(e)[:120]}")
    try:
        from datetime import timedelta
        moc = datetime.now() - timedelta(hours=24)
        bat = []
        nk = Path("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY/xoay-vong.log")
        for ln in (nk.read_text(errors="replace").splitlines()[-200:] if nk.exists() else []):
            try:
                t = datetime.strptime(ln[:16], "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            if t >= moc and ("THU-LAI" in ln or "LOI" in ln or "GIỮ" in ln):
                bat.append("dựng: " + ln[17:].split("/")[-1][:70])
        for f, khoa in ((HERE / "tu-dang.log", "LỖI"), (Path.home() / "DIA_DANH_STUDIO/logs/canh-gac.log", "Tắt bản dựng")):
            for ln in (f.read_text(errors="replace").splitlines()[-200:] if f.exists() else []):
                try:
                    t = datetime.strptime(ln[:16], "%Y-%m-%d %H:%M")
                except ValueError:
                    continue
                if t >= moc and khoa in ln:
                    bat.append(__import__("re").sub(r"^[\d\-: \t]+", "", ln)[:90])
        lines.append("")
        lines.append("Bất thường 24 giờ: " + ("; ".join(bat[:5]) if bat else "không có"))
    except Exception as e:  # noqa: BLE001
        errors.append(f"bất thường: {str(e)[:120]}")

    # 19/12 anh: hằng ngày học từ video viral — 3 dòng do lịch "học viral" 6h30 ghi lên NAS
    try:
        vf = Path("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Tu-duy/VIRAL-HOM-NAY.md")
        if vf.exists() and datetime.fromtimestamp(vf.stat().st_mtime).date() == datetime.now().date():
            txt = vf.read_text(encoding="utf-8")
            khoi = txt.split("## 3 dòng cho anh", 1)[1].split("\n## ", 1)[0] if "## 3 dòng cho anh" in txt else ""
            dong = [x.strip() for x in khoi.splitlines() if x.strip().startswith("- ")][:3]
            if dong:
                lines.append("")
                lines.append("🔥 Viral hôm nay (đã học):")
                lines += ["• " + x[2:][:140] for x in dong]
    except Exception as e:  # noqa: BLE001
        errors.append(f"viral: {str(e)[:120]}")

    if errors:
        lines.append("")
        lines.append("⚠️ Lỗi: " + " | ".join(str(e)[:160] for e in errors[:4]))
    lines.append("")
    lines.append("(Số liệu YouTube trễ 1–2 ngày.)")
    return "\n".join(lines)


def main() -> int:
    text = build()
    if "--thu" in sys.argv:
        print(text)
        return 0
    # 19/12 anh: mọi dữ liệu nhớ lưu NAS → 00_TRI_NAO/Bao-cao/ngay (bản báo cáo) + so-lieu (số liệu thô để học)
    try:
        goc = Path("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao")
        for sub in ("ngay", "so-lieu"):
            (goc / sub).mkdir(parents=True, exist_ok=True)
        (goc / "ngay" / f"{datetime.now():%Y-%m-%d}.md").write_text(text + "\n", encoding="utf-8")
        (goc / "so-lieu" / f"{datetime.now():%Y-%m-%d}.json").write_text(
            json.dumps(globals().get("_YX") or {}, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:  # noqa: BLE001  NAS lỗi: vẫn gửi Zalo, chỉ không lưu
        print(f"không lưu được báo cáo lên NAS: {str(e)[:120]}")
    sys.path.insert(0, str(OLD_SYSTEM))
    try:
        from studio.bao_zalo import gui  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return 0
    ok = gui(text)
    print(f"{datetime.now():%Y-%m-%d %H:%M} {'đã gửi' if ok else 'chưa gửi (thiếu token hoặc lỗi mạng)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
