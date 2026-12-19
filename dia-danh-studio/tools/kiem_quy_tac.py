"""Rule checker (anh 17/12: "hệ thống vận hành theo quy tắc"). Reads config/quy-tac.yaml and checks the live system
against it. READ-ONLY: it never moves, fixes or deletes anything; it only reports.

Output: 07_NHAT_KY/kiem-quy-tac.md (on the NAS, or the local stand-in while the NAS is down) + exit code
  0 = no LOI (errors), 1 = at least one LOI.  CANH-BAO (warnings) never fail the run.

  python tools/kiem_quy_tac.py              # check, write the report, print a summary
  python tools/kiem_quy_tac.py --zalo       # also send the summary to Zalo when there is an error
  python tools/kiem_quy_tac.py --goc DIR    # check another tree (tests)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "config" / "quy-tac.yaml"


class Report:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str]] = []  # (level, rule, message)

    def loi(self, rule: str, msg: str) -> None:
        self.items.append(("LOI", rule, msg))

    def canh_bao(self, rule: str, msg: str) -> None:
        self.items.append(("CANH-BAO", rule, msg))

    def ok(self, rule: str, msg: str) -> None:
        self.items.append(("DAT", rule, msg))

    def count(self, level: str) -> int:
        return sum(1 for lv, _, _ in self.items if lv == level)


def load_rules(path: Path = RULES) -> dict:
    r = yaml.safe_load(path.read_text(encoding="utf-8"))
    for k in ("nas_root", "local_standin", "app_root"):
        r[k] = Path(os.path.expanduser(r[k]))
    return r


def nas_alive(nas: Path, timeout: int = 20) -> bool:
    """A stale SMB mount can hang stat(): test in a subprocess with a timeout."""
    try:
        return subprocess.run(["/bin/test", "-d", str(nas / "07_NHAT_KY")], timeout=timeout).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def dir_gb(p: Path) -> float:
    total = 0
    for f in p.rglob("*"):
        try:
            if f.is_file() and not f.is_symlink():
                total += f.stat().st_size
        except OSError:
            pass
    return total / 1e9


# ----------------------------------------------------------------------------- checks

def check_tree(r: dict, goc: Path, rep: Report) -> None:
    missing = [d for d in r["tree"] if not (goc / d).is_dir()]
    if missing:
        rep.loi("R2", f"Thiếu thư mục bắt buộc trên NAS: {', '.join(missing)}")
    else:
        rep.ok("R2", f"Đủ {len(r['tree'])} thư mục bắt buộc")
    dau_ra = goc / "05_DAU_RA"
    if dau_ra.is_dir():
        extra = sorted(p.name for p in dau_ra.iterdir() if p.name not in r["allowed_in_dau_ra"] and not p.name.startswith("."))
        if extra:
            rep.canh_bao("R2", f"05_DAU_RA có mục sai chỗ (không thuộc cây chuẩn): {', '.join(extra)}")


def check_links(r: dict, nas_ok: bool, rep: Report) -> None:
    app = r["app_root"]
    if not app.exists():
        rep.canh_bao("R1", f"Không thấy thư mục mã đang chạy {app} (bỏ qua kiểm lối tắt)")
        return
    for name, sub in r["links"].items():
        link = app / name
        if not link.is_symlink():
            rep.loi("R1", f"{name}/ trong mã nguồn không phải lối tắt sang NAS (dữ liệu đang nằm trên ổ Mac)")
            continue
        target = Path(os.readlink(link))
        if target == r["nas_root"] / sub:
            continue
        if target == r["local_standin"] / sub:
            if nas_ok:
                rep.loi("R1", f"NAS đã về nhưng {name}/ vẫn trỏ vào kho tạm trên Mac ({target}); cần đồng bộ lên NAS")
            else:
                rep.canh_bao("R1", f"NAS lỗi: {name}/ đang dùng kho tạm trên Mac (đúng quy tắc lưu tạm)")
            continue
        rep.loi("R1", f"{name}/ trỏ sai chỗ: {target}")


def check_queues(r: dict, goc: Path, rep: Report) -> list[Path]:
    data = goc / "06_DU_LIEU"
    pat, legacy = re.compile(r["naming"]["script"]), re.compile(r["naming"]["script_legacy"])
    scripts: list[Path] = []
    for q in ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-tam-dung"):
        d = data / q
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.json")):
            if pat.match(f.name):
                if q != "kich-ban-tam-dung":
                    scripts.append(f)
            elif legacy.match(f.name):
                rep.canh_bao("R3", f"{q}/{f.name}: tên kiểu cũ, nên đổi sang <yyyymmddHHMM>_<tiền tố>-<nơi>.json")
            else:
                rep.loi("R3", f"{q}/{f.name}: tên tệp sai quy ước")
        if q == "kich-ban-tam-dung":
            for f in d.glob("*.json"):
                if pat.match(f.name) and not f.with_suffix(".LY-DO.txt").exists():
                    rep.canh_bao("R7", f"kich-ban-tam-dung/{f.name}: thiếu {f.stem}.LY-DO.txt (lý do dừng)")
        if q == "kich-ban-cho":
            for m in r["naming"]["markers"]:
                for f in d.glob("*" + m):
                    if not (d / (f.name[: -len(m)] + ".json")).exists():
                        if m == ".dang-dung":
                            rep.loi("R7", f"kich-ban-cho/{f.name}: khóa dựng mồ côi (không còn kịch bản)")
                        else:
                            rep.canh_bao("R3", f"kich-ban-cho/{f.name}: dấu mồ côi, kịch bản đã đi khỏi hàng chờ")
    return scripts


def _beats(d: dict) -> list[dict]:
    return [b for s in d.get("segments", []) for b in s.get("beats", [])]


def check_script(r: dict, f: Path, rep: Report) -> None:
    rule = r["script"]
    name = f"{f.parent.name}/{f.name}"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        rep.loi("R4", f"{name}: không đọc được JSON ({e.__class__.__name__})")
        return
    meta = d.get("meta", {})
    miss = [k for k in rule["required_meta"] if not meta.get(k)] + [k for k in rule["required_top"] if not d.get(k)]
    if miss:
        rep.loi("R4", f"{name}: thiếu {', '.join(miss)}")
    pc = meta.get("plan_channel")
    if pc and pc not in r["channels"] and not str(meta.get("nguon", "")).startswith("kenh-ngoai/"):
        rep.loi("R3", f"{name}: kênh '{pc}' không có trong danh sách kênh")
    out = str(meta.get("out", ""))
    if pc and out and not re.match(rf"^KENH/{re.escape(pc)}/" + r["naming"]["episode"][1:], out):
        rep.loi("R3", f"{name}: meta.out '{out}' sai quy ước KENH/<kênh>/<yyyy-mm-dd>_<slug>")
    for k, v in meta.items():
        if isinstance(v, str) and v.startswith(("/Users/", "~/")):
            rep.canh_bao("R1", f"{name}: meta.{k} trỏ vào ổ Mac ({v}); dữ liệu phải nằm trên NAS")
    beats = _beats(d)
    if not beats:
        rep.loi("R4", f"{name}: không có câu (beat) nào")
        return
    if meta.get("market", "en") == "en":
        words = sum(len(str(b.get("text", "")).split()) for b in beats)
        if words < rule["min_words_en"]:
            # warning only: the storyboard gate measures the real voice length and has the final say
            rep.canh_bao("R4", f"{name}: {words} từ, dưới {rule['min_words_en']} (có thể ngắn hơn 8 phút)")
    no_query = [i for i, b in enumerate(beats) if not (b.get("query") or b.get("cluster"))]
    if no_query:
        rep.loi("R4", f"{name}: {len(no_query)} câu không ghi cảnh (query/cluster): câu {no_query[:10]}")
    full = sum(1 for b in beats if len(b.get("cluster") or []) >= rule["min_cluster_items"])
    if full / len(beats) < rule["min_cluster_share"]:
        rep.canh_bao("R4", f"{name}: chỉ {full}/{len(beats)} câu có cụm ≥ {rule['min_cluster_items']} cảnh (toàn – trung – cận)")
    first_fx = beats[0].get("fx", [])
    if not any(x.get("type") in rule["hook_fx_types"] and float(x.get("at", 0)) <= rule["hook_fx_at_max"] for x in first_fx):
        rep.loi("R4", f"{name}: câu mở đầu không có chữ/số bật lên ở giây đầu")


def check_episodes(r: dict, goc: Path, rep: Report) -> None:
    kenh = goc / "05_DAU_RA" / "KENH"
    if not kenh.is_dir():
        return
    pat = re.compile(r["naming"]["episode"])
    n = 0
    for ch in sorted(p for p in kenh.iterdir() if p.is_dir()):
        if ch.name not in r["channels"] and not ch.name.startswith(r.get("external", {}).get("output_prefix", "\0")):
            rep.canh_bao("R3", f"05_DAU_RA/KENH/{ch.name}: thư mục kênh không có trong danh sách kênh")
        for ep in sorted(p for p in ch.iterdir() if p.is_dir()):
            n += 1
            if not pat.match(ep.name):
                rep.canh_bao("R3", f"KENH/{ch.name}/{ep.name}: tên tập sai quy ước <yyyy-mm-dd>_<slug>")
            extra = sorted(x.name for x in ep.iterdir()
                           if x.name not in r.get("episode_allowed", []) and not x.name.startswith("."))
            if extra:
                rep.canh_bao("R6", f"KENH/{ch.name}/{ep.name}: có thứ không dùng để đăng (chờ anh duyệt dọn): {', '.join(extra[:6])}")
            if (ep / "video.mp4").exists():
                miss = [x for x in r["episode_files"] if not (ep / x).exists()]
                if miss:
                    rep.loi("R6", f"KENH/{ch.name}/{ep.name}: tập đã dựng nhưng thiếu {', '.join(miss)}")
    rep.ok("R6", f"Đã kiểm {n} thư mục tập")


def check_music(r: dict, goc: Path, rep: Report) -> None:
    """R4.9: only CC0 / public domain, YouTube Audio Library or self-made music; Jamendo and CC BY are blocked."""
    folder = (goc / r["music"]["credits_file"]).parent
    if not folder.is_dir():
        return
    sys.path.insert(0, str(ROOT))
    from studio import kiem_nhac
    credits, banned = kiem_nhac._credits(folder), kiem_nhac._banned(folder)
    tracks = [p for p in folder.glob("*/*") if p.suffix.lower() in r["music"]["extensions"] and p.parent.name != "_cam"]
    bad = [(p, why) for p in tracks for ok, why in [kiem_nhac.verdict(folder, p, credits, banned)] if not ok]
    safe = len(tracks) - len(bad)
    if not safe:
        rep.loi("R4", f"Kho nhạc không có bài nào qua kiểm bản quyền ({len(tracks)} bài đều bị chặn): đội dựng sẽ giữ hàng. "
                      "Cần nhạc CC0 hoặc YouTube Audio Library")
    else:
        rep.ok("R4", f"{safe}/{len(tracks)} bài nhạc qua kiểm bản quyền")
    if bad:
        rep.canh_bao("R4", f"{len(bad)} bài nhạc bị chặn, máy sẽ không dùng: "
                           + "; ".join(f"{p.parent.name}/{p.name} ({why})" for p, why in bad[:4]))


def check_post_credits(r: dict, goc: Path, rep: Report) -> None:
    """R4.9: the music credit line must be in the video description (DANG-BAI.txt), not only in CREDITS.txt."""
    kenh = goc / "05_DAU_RA" / "KENH"
    if not kenh.is_dir():
        return
    missing = []
    for post in kenh.glob("*/*/DANG-BAI.txt"):
        try:
            if not re.search(r"^\s*Music:", post.read_text(encoding="utf-8", errors="ignore"), re.M | re.I):
                missing.append(f"{post.parent.parent.name}/{post.parent.name}")
        except OSError:
            pass
    if missing:
        rep.canh_bao("R4", f"{len(missing)} tập có mô tả đăng thiếu dòng ghi công nhạc 'Music: ...': {', '.join(missing[:5])}")


def _external_status(r: dict, goc: Path) -> dict[str, str]:
    ext = r.get("external")
    root = goc / ext["root"] if ext else None
    out = {}
    if root and root.is_dir():
        for d in root.iterdir():
            if d.is_dir():
                f = d / ext["register_file"]
                m = re.search(r"^trang_thai:\s*([a-z-]+)", f.read_text(encoding="utf-8"), re.M) if f.exists() else None
                out[d.name] = m.group(1) if m else ""
    return out


def check_external(r: dict, goc: Path, scripts: list[Path], rep: Report) -> None:
    """R11: outside channels need anh's decision; their scripts need a script-team approval before building."""
    ext = r.get("external")
    if not ext:
        return
    status = _external_status(r, goc)
    for name, st in status.items():
        folder = goc / ext["root"] / name
        if st not in ext["statuses"]:
            rep.loi("R11", f"kenh-ngoai/{name}: chưa có DANG-KY.md với trang_thai hợp lệ; bot Zalo phải báo anh trước")
        elif st == "cho-anh-duyet":
            rep.canh_bao("R11", f"kenh-ngoai/{name}: đang chờ anh quyết ưu tiên hay xếp hàng")
        if st not in ext["accepted"] and any((folder / "nhan").glob("*.json")):
            rep.loi("R11", f"kenh-ngoai/{name}: đã nhận kịch bản dù anh chưa đồng ý (trạng thái '{st or 'trống'}')")
        for f in (folder / "tra-lai").glob("*.json"):
            if not f.with_suffix(".LY-DO.txt").exists():
                rep.canh_bao("R11", f"kenh-ngoai/{name}/tra-lai/{f.name}: thiếu .LY-DO.txt ghi phải sửa gì")
    for f in scripts:
        try:
            meta = json.loads(f.read_text(encoding="utf-8")).get("meta", {})
        except (OSError, ValueError):
            continue
        src = str(meta.get("nguon", ""))
        if not src.startswith("kenh-ngoai/"):
            continue
        name = src.split("/", 1)[1]
        if status.get(name) not in ext["accepted"]:
            rep.loi("R11", f"{f.parent.name}/{f.name}: kịch bản kênh ngoài '{name}' chưa được anh nhận")
        if not (meta.get("duyet_kich_ban") or {}).get("nguoi"):
            rep.loi("R11", f"{f.parent.name}/{f.name}: kịch bản kênh ngoài chưa được đội kịch bản soát duyệt, không được dựng")


def check_mac(r: dict, nas_ok: bool, rep: Report) -> None:
    free = shutil.disk_usage(Path.home()).free / 1e9
    if free < r["mac"]["min_free_gb"]:
        rep.loi("R1", f"Ổ Mac còn {free:.0f} GB (< {r['mac']['min_free_gb']} GB): các đội đang tự dừng")
    elif free < r["mac"]["warn_free_gb"]:
        rep.canh_bao("R1", f"Ổ Mac còn {free:.0f} GB")
    st = r["local_standin"]
    if st.is_dir():
        gb = dir_gb(st)
        if gb > r["mac"]["standin_max_gb"]:
            rep.loi("R1", f"Kho tạm trên Mac {gb:.1f} GB, vượt {r['mac']['standin_max_gb']} GB")
        elif nas_ok and gb > 0.05:
            rep.canh_bao("R1", f"NAS đang chạy nhưng kho tạm trên Mac còn {gb:.1f} GB chưa đẩy lên")


# ----------------------------------------------------------------------------- main

def run(r: dict, goc: Path | None = None, check_live: bool = True) -> Report:
    rep = Report()
    nas_ok = nas_alive(r["nas_root"]) if goc is None else True
    goc = goc or (r["nas_root"] if nas_ok else r["local_standin"])
    if goc is None or not goc.exists():
        rep.loi("R1", "Không thấy NAS lẫn kho tạm")
        return rep
    check_tree(r, goc, rep)
    if check_live:
        check_links(r, nas_ok, rep)
        check_mac(r, nas_ok, rep)
    scripts = check_queues(r, goc, rep)
    for f in scripts:
        check_script(r, f, rep)
    check_external(r, goc, scripts, rep)
    check_episodes(r, goc, rep)
    check_music(r, goc, rep)
    check_post_credits(r, goc, rep)
    return rep


def to_markdown(rep: Report) -> str:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"# Kiểm quy tắc cốt lõi — {now}", "",
             f"**{rep.count('LOI')} lỗi · {rep.count('CANH-BAO')} cảnh báo · {rep.count('DAT')} mục đạt.** "
             "Quy tắc: QUY-TAC-COT-LOI.md. Bước kiểm chỉ đọc, không tự sửa hay xóa gì.", ""]
    for level, title in (("LOI", "Lỗi (phải sửa)"), ("CANH-BAO", "Cảnh báo"), ("DAT", "Đạt")):
        rows = [f"- **{rule}** {msg}" for lv, rule, msg in rep.items if lv == level]
        if rows:
            lines += [f"## {title}", "", *rows, ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zalo", action="store_true", help="send a Zalo summary when there is an error")
    ap.add_argument("--goc", help="check this tree instead of the NAS (tests); skips live link/disk checks")
    a = ap.parse_args()
    r = load_rules()
    goc = Path(a.goc) if a.goc else None
    rep = run(r, goc, check_live=goc is None)
    md = to_markdown(rep)
    base = goc or (r["nas_root"] if nas_alive(r["nas_root"]) else r["local_standin"])
    out = base / "07_NHAT_KY" / "kiem-quy-tac.md"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
    except OSError as e:
        print("không ghi được báo cáo:", e)
    print(md.split("\n")[2])
    for lv, rule, msg in rep.items:
        if lv != "DAT":
            print(f"  {lv} {rule}: {msg}")
    if a.zalo and rep.count("LOI"):
        try:
            sys.path.insert(0, str(ROOT))
            from studio import bao_zalo
            top = "\n".join(f"- {m}" for lv, _, m in rep.items if lv == "LOI")[:900]
            bao_zalo.gui(f"⚠️ Kênh YTB: kiểm quy tắc thấy {rep.count('LOI')} lỗi.\n{top}\nChi tiết: 07_NHAT_KY/kiem-quy-tac.md")
        except Exception:  # noqa: BLE001  a failed notification must never break anything
            pass
    return 1 if rep.count("LOI") else 0


if __name__ == "__main__":
    sys.exit(main())
