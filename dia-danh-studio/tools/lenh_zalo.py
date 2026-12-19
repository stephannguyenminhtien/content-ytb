"""Fixed command table for anh's Zalo bot (tools/bot_zalo.py). No shell, no free-form actions.

Every message goes through these steps:
  1. keyword rules (Vietnamese, accents optional) pick ONE command from the table below;
  2. questions, and sentences no rule matches, go to tools/hieu_cau_hoi.py (Gemini free → local qwen3/gemma3):
     a question gets a focused answer from real data; a proposed action is never run directly: anh must answer
     'đồng ý' first; unrelated questions get "không biết";
  3. each command is a Python function that checks its input before touching any file;
  4. dangerous commands (they move, overwrite or delete) wait for 'đồng ý' within 5 minutes;
  5. every message and its result is written to logs/lenh-zalo.log (+ 07_NHAT_KY/lenh-zalo.log on the NAS).

Commands:
  nạp kịch bản          inbox 06_DU_LIEU/kich-ban-nap/*.json (+ <ten>.vi.json) and samples/*.en.json → kich-ban-ra-soat
  tình hình             status (finished, building, queues)
  mới nhất              last finished episode
  dừng / chạy           pause / resume every team (data/DUNG.flag)
  dựng lại tập X        [xác nhận] script from kich-ban-da-dung back to kich-ban-cho, old output kept as .ban-cu
  bỏ tập X              [xác nhận] script from the queues to kich-ban-tam-dung (reversible)
  gửi lại video X       send the phone copies of episode X again
  dọn ổ                 [xác nhận] delete temp work folders (_work, _tmp) and .ban-cu outputs
  giúp                  this list
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import sys
import threading
import time
import unicodedata
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import du_an  # noqa: E402
from studio.common import load_channels, path_of  # noqa: E402

STUDIO_HOME = du_an.HOME
LOGS = STUDIO_HOME / "logs"
PENDING = LOGS / "lenh-cho-xac-nhan.json"
SAMPLES_LEDGER = LOGS / "nap-samples-da-xu-ly.json"
CONFIRM_SECONDS = 300
MIN_WORDS = du_an.MIN_WORDS_EN  # ≈ 8 minutes at the real EN reading speed (see memory: 2.25–2.35 words/s)
INBOX = "kich-ban-nap"
QUEUES = ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-da-dung", "kich-ban-tam-dung")
SIDECARS = (".tai-xong", ".danh-sach-canh", ".lan-thu")
DANGEROUS = {"dung_lai", "bo_tap", "don_o", "bo_de_tai", "khoi_dong_lai", "dong_bo_nas", "day_git"}
ACTIONS = DANGEROUS | {"giao_viec", "nap", "dung", "chay", "gui_lai", "de_xuat", "ra_lai", "dung_doi", "chay_doi", "tai_nhac"}
READ_ONLY = {"viec_agent", "tinh_hinh", "moi_nhat", "giup", "de_tai", "ly_do", "cac_doi", "nhat_ky", "nas", "kiem_ban_tam", "git", "nhac"}

HELP = ("📋 Lệnh anh nhắn được:\n"
        "• nạp kịch bản: nạp kịch bản mới vào hàng chờ\n"
        "• tình hình · mới nhất\n"
        "• dừng · chạy\n"
        "• dựng lại tập <tên>  (cần 'đồng ý')\n"
        "• bỏ tập <tên>  (cần 'đồng ý')\n"
        "• gửi lại video <tên>\n"
        "• dọn ổ  (cần 'đồng ý')\n"
        "Đề tài, kịch bản:\n"
        "• đề tài · đề xuất đề tài\n"
        "• thêm đề tài <Nơi> kênh <kênh> góc <góc nhìn>\n"
        "• bỏ đề tài <tên>  (cần 'đồng ý')\n"
        "• lý do tập <tên> · rà lại tập <tên>\n"
        "Các đội (viết, tải, dựng, tự sửa):\n"
        "• các đội · nhật ký đội <tên>\n"
        "• dừng đội <tên> · chạy đội <tên>\n"
        "• khởi động lại đội <tên>  (cần 'đồng ý')\n"
        "NAS, Git, nhạc:\n"
        "• nas · kiểm bản tạm · đồng bộ nas (cần 'đồng ý')\n"
        "• git · đẩy git (cần 'đồng ý')\n"
        "• nhạc nền · tải nhạc <calm/epic/…>\n"
        "Giao việc cho agent:\n"
        "• giao việc: <nội dung> · việc agent\n"
        "Hỏi tự do: anh cứ hỏi bất kỳ điều gì về hệ thống (bao giờ xong, vì sao dừng, ổ còn bao nhiêu...), "
        "em trả lời từ số liệu thật.\n"
        "Lệnh cần xác nhận: anh nhắn 'đồng ý' trong 5 phút, hoặc 'hủy'.")

FILLER = {"tap", "video", "lai", "cho", "anh", "em", "di", "nhe", "nha", "khoi", "hang", "giup", "voi", "ban", "cua",
          "ra", "the", "dung", "bo", "gui", "xoa", "kich", "va", "o", "a", "ah", "cai", "lam", "minh", "hom", "nay", "clip", "xem", "oi"}


def plain(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower().replace("đ", "d").replace("Đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


def now() -> str:
    return f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}"


# ---------------------------------------------------------------- journal
def ghi_nhat_ky(entry: dict) -> None:
    line = json.dumps({"luc": now(), **entry}, ensure_ascii=False) + "\n"
    LOGS.mkdir(parents=True, exist_ok=True)
    with (LOGS / "lenh-zalo.log").open("a", encoding="utf-8") as f:
        f.write(line)
    try:  # best effort copy on the NAS log folder, never block the bot on a hung NAS
        from studio.goc import nas_ok, NAS
        if nas_ok(timeout=5):
            with (NAS / "07_NHAT_KY" / "lenh-zalo.log").open("a", encoding="utf-8") as f:
                f.write(line)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- pending confirmation
def dat_cho(lenh: str, target: str, mo_ta: str) -> str:
    LOGS.mkdir(parents=True, exist_ok=True)
    PENDING.write_text(json.dumps({"lenh": lenh, "target": target, "mo_ta": mo_ta,
                                   "het_han": time.time() + CONFIRM_SECONDS}, ensure_ascii=False), encoding="utf-8")
    return f"⚠️ {mo_ta}\nAnh nhắn 'đồng ý' trong 5 phút để em làm, hoặc 'hủy'."


def lay_cho() -> dict | None:
    try:
        p = json.loads(PENDING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return p


def xoa_cho() -> None:
    PENDING.unlink(missing_ok=True)


# ---------------------------------------------------------------- helpers
def data() -> Path:
    return path_of("data")


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def known_slugs() -> set[str]:
    out = set()
    for qn in QUEUES:
        for p in (data() / qn).glob("*.json"):
            slug = (_read(p).get("meta") or {}).get("slug")
            if slug:
                out.add(slug)
    return out


def kiem_tra_kich_ban(s) -> str | None:
    """Return the reason a script cannot enter the queue, or None when it can."""
    if not isinstance(s, dict):
        return "không phải kịch bản (JSON sai dạng)"
    segs = s.get("segments")
    if not isinstance(segs, list) or not segs:
        return "không có phần segments"
    beats = [b for g in segs if isinstance(g, dict) for b in (g.get("beats") or []) if isinstance(b, dict)]
    if not beats or any(not str(b.get("text", "")).strip() for b in beats):
        return "có câu trống hoặc không có câu nào"
    m = s.get("meta") or {}
    miss = [k for k in ("channel", "landmark", "fallback", "slug", "out") if not m.get(k)]
    if miss:
        return "thiếu thông tin meta: " + ", ".join(miss)
    if m["channel"] not in {c["id"] for c in load_channels()[1]}:
        return f"không có kênh '{m['channel']}'"
    if not str(m["out"]).startswith("KENH/") or ".." in str(m["out"]):
        return "meta.out phải nằm trong KENH/"
    vi = m.get("vi_script")
    if not vi:
        return "thiếu bản tiếng Việt (meta.vi_script)"
    if not Path(vi).exists():
        return f"không thấy bản tiếng Việt {Path(vi).name}"
    words = sum(len(str(b["text"]).split()) for b in beats)
    if words < MIN_WORDS:
        return f"ngắn quá: {words} từ (cần ≥ {MIN_WORDS} từ để đủ 8 phút)"
    return None


def tim(arg: str, folders: list[Path], pattern: str = "*.json") -> list[Path]:
    """Find episodes whose file name or landmark contains every word anh typed."""
    toks = [w for w in plain(arg).split() if w not in FILLER]
    if not toks:
        return []
    hits = []
    for d in folders:
        for p in sorted(d.glob(pattern)):
            hay = plain(p.name.replace("-", " ").replace("_", " "))
            if p.is_file() and p.suffix == ".json":
                hay += " " + plain((_read(p).get("meta") or {}).get("landmark", ""))
            if all(t in hay for t in toks):
                hits.append(p)
    return hits


def _ten(p: Path) -> str:
    return re.sub(r"^\d{12}_", "", p.stem)


def _nhieu(hits: list[Path]) -> str:
    return "Có nhiều tập khớp: " + ", ".join(_ten(h) for h in hits[:8]) + ". Anh ghi rõ tên hơn nhé."


# ---------------------------------------------------------------- commands
def nap() -> str:
    d = data()
    inbox = d / INBOX
    for sub in ("", "da-nap", "bi-loai", "da-co"):
        (inbox / sub).mkdir(parents=True, exist_ok=True)
    vi_store = d / "kich-ban-vi"
    vi_store.mkdir(exist_ok=True)
    review = d / "kich-ban-ra-soat"
    review.mkdir(exist_ok=True)
    try:
        ledger = json.loads(SAMPLES_LEDGER.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ledger = {}
    seen = known_slugs()
    places = set()  # anh 17/12: no two scripts for the same place on the same channel
    for qn in ("kich-ban-ra-soat", "kich-ban-cho", "kich-ban-da-dung"):
        for q in (d / qn).glob("*.json"):
            m0 = _read(q).get("meta") or {}
            places.add((m0.get("plan_channel") or m0.get("channel"), plain(m0.get("landmark", ""))))
    cands = [(p, "inbox") for p in sorted(inbox.glob("*.json")) if not p.name.endswith(".vi.json")]
    cands += [(p, "samples") for p in sorted((ROOT / "samples").glob("*.en.json"))
              if ledger.get(p.name) != p.stat().st_mtime]
    added, rejected, skipped = [], [], []
    for p, src in cands:
        stem = re.sub(r"^\d{12}_", "", re.sub(r"(\.en)?\.json$", "", p.name))
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            s = None
        if src == "inbox" and isinstance(s, dict):  # a <ten>.vi.json dropped next to it becomes the VI track
            sib = inbox / f"{stem}.vi.json"
            m = s.setdefault("meta", {})
            if sib.exists() and not (m.get("vi_script") and Path(m["vi_script"]).exists()):
                dst = vi_store / sib.name
                shutil.copy(sib, dst)
                m["vi_script"] = str(dst)
        reason = kiem_tra_kich_ban(s) if s is not None else "JSON hỏng, không đọc được"
        slug = ((s or {}).get("meta") or {}).get("slug") if isinstance(s, dict) else None
        m1 = ((s or {}).get("meta") or {}) if isinstance(s, dict) else {}
        place_key = (m1.get("plan_channel") or m1.get("channel"), plain(m1.get("landmark", "")))
        if not reason and (slug in seen or place_key in places):
            skipped.append(stem)
            if src == "inbox":
                shutil.move(str(p), inbox / "da-co" / p.name)
        elif reason:
            rejected.append((stem, reason))
            if src == "inbox":
                shutil.move(str(p), inbox / "bi-loai" / p.name)
                (inbox / "bi-loai" / f"{stem}.LY-DO.txt").write_text(reason + "\n", encoding="utf-8")
        else:
            dst = review / f"{dt.datetime.now():%Y%m%d%H%M}_{stem}.json"
            dst.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
            seen.add(slug)
            places.add(place_key)
            added.append(stem)
            if src == "inbox":
                shutil.move(str(p), inbox / "da-nap" / p.name)
        if src == "samples":
            ledger[p.name] = p.stat().st_mtime
    SAMPLES_LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")
    where = f"{inbox.resolve()} và samples/"
    if not cands:
        return f"📥 Không có kịch bản mới. Thư mục nạp: {inbox.resolve()}\nAnh thả file <ten>.json (kèm <ten>.vi.json) vào đó rồi nhắn 'nạp kịch bản'."
    lines = [f"📥 Nạp kịch bản (từ {where}):",
             f"• Đã nạp {len(added)}: {', '.join(added) or 'không'}",
             f"• Bị loại {len(rejected)}" + (": " + "; ".join(f"{n} ({r})" for n, r in rejected[:6]) if rejected else ""),
             f"• Bỏ qua {len(skipped)} vì đã có trong hàng/đã dựng" + (f": {', '.join(skipped[:8])}" if skipped else "")]
    n_review = len(list(review.glob("*.json")))
    lines.append(f"Hàng rà hình giờ có {n_review} kịch bản; đội tải rà mỗi ~20 giây rồi chuyển sang hàng dựng.")
    return "\n".join(lines)


def dung() -> str:
    (data() / "DUNG.flag").write_text(f"{now()} anh tạm dừng qua Zalo\n", encoding="utf-8")
    return "⏸ Đã tạm dừng: các đội làm xong việc đang dở rồi nghỉ. Nhắn 'chạy' để chạy tiếp."


def chay() -> str:
    flags = [data() / "DUNG.flag"] + list(data().glob("DUNG-*.flag"))
    gone = [f.name for f in flags if f.exists()]
    for f in flags:
        f.unlink(missing_ok=True)
    return "▶️ Đã cho chạy tiếp" + (f" (gỡ {', '.join(gone)})." if gone else " (không có cờ dừng nào).")


def dung_lai(arg: str, confirmed: bool = False, target: str = "") -> str:
    if confirmed:
        job = Path(target)
        if not job.exists():
            return "Kịch bản này không còn trong kich-ban-da-dung nữa, em không làm."
        q = data() / "kich-ban-cho"
        meta = _read(job).get("meta") or {}
        old = path_of("output") / meta.get("out", "")
        kept = ""
        if meta.get("out") and old.is_dir():
            bk = old.with_name(old.name + ".ban-cu")
            if bk.exists():
                shutil.rmtree(bk)
            old.rename(bk)
            kept = f" Bản cũ giữ ở {bk.name}."
        for ext in SIDECARS[:1]:
            sc = job.with_suffix(ext)
            if sc.exists():
                shutil.move(str(sc), q / sc.name)
        shutil.move(str(job), q / job.name)
        (q / job.with_suffix(".lan-thu").name).unlink(missing_ok=True)
        return f"🔁 Đã đưa {_ten(job)} vào hàng dựng lại.{kept} Xong em gửi video như thường."
    if not arg:
        return "Anh ghi tên tập cần dựng lại, ví dụ: 'dựng lại tập Bali'."
    if tim(arg, [data() / "kich-ban-cho"]):
        return "Tập này đang có trong hàng dựng rồi, không cần dựng lại."
    hits = tim(arg, [data() / "kich-ban-da-dung"])
    if not hits:
        return f"Em không thấy tập nào đã dựng khớp '{arg}'."
    if len(hits) > 1:
        return _nhieu(hits)
    meta = _read(hits[0]).get("meta") or {}
    return dat_cho("dung_lai", str(hits[0]),
                   f"Dựng lại tập {_ten(hits[0])} ({meta.get('landmark', '')}). Video cũ sẽ đổi tên thành .ban-cu và bị thay bằng bản mới.")


def bo_tap(arg: str, confirmed: bool = False, target: str = "") -> str:
    park = data() / "kich-ban-tam-dung"
    if confirmed:
        job = Path(target)
        if not job.exists():
            return "Kịch bản này không còn trong hàng nữa, em không làm."
        if job.with_suffix(".dang-dung").exists():
            return "Tập này vừa bắt đầu dựng nên em không bỏ giữa chừng được."
        park.mkdir(exist_ok=True)
        for ext in SIDECARS:
            sc = job.with_suffix(ext)
            if sc.exists():
                shutil.move(str(sc), park / sc.name)
        shutil.move(str(job), park / job.name)
        (park / f"{job.stem}.LY-DO.txt").write_text(f"anh bỏ khỏi hàng qua Zalo lúc {now()}\n", encoding="utf-8")
        return f"🗂 Đã bỏ {_ten(job)} khỏi hàng, cất ở kich-ban-tam-dung (lấy lại được)."
    if not arg:
        return "Anh ghi tên tập cần bỏ, ví dụ: 'bỏ tập Seoul'."
    hits = tim(arg, [data() / "kich-ban-ra-soat", data() / "kich-ban-cho"])
    if not hits:
        return f"Em không thấy tập nào đang chờ khớp '{arg}'."
    if len(hits) > 1:
        return _nhieu(hits)
    if hits[0].with_suffix(".dang-dung").exists():
        return f"Tập {_ten(hits[0])} đang dựng nên em không bỏ giữa chừng được."
    return dat_cho("bo_tap", str(hits[0]), f"Bỏ tập {_ten(hits[0])} khỏi hàng ({hits[0].parent.name}), cất sang kich-ban-tam-dung.")


def _phone_files(folder: Path) -> list[Path]:
    phone = folder / "xem-tren-dien-thoai"
    parts = sorted(phone.glob("*-en-gui-nhanh*.mp4")) or sorted(phone.glob("*-en-720p.mp4"))[:1]
    return parts + sorted(phone.glob("*short-*-dien-thoai.mp4"))


def gui_lai(arg: str) -> str:
    if not arg:
        return "Anh ghi tên tập cần gửi lại, ví dụ: 'gửi lại video Bali'."
    kenh = path_of("output") / "KENH"
    hits = [h for h in tim(arg, [c for c in kenh.iterdir() if c.is_dir()], "*") if h.is_dir() and not h.name.endswith(".ban-cu")]
    if not hits:
        return f"Em không thấy tập đã xong nào khớp '{arg}'."
    if len(hits) > 1:
        return _nhieu(hits)
    files = _phone_files(hits[0])
    if not files:
        return f"Tập {hits[0].name} chưa có bản điện thoại để gửi."

    def _send():
        from studio import bao_zalo
        ok = sum(bao_zalo.gui_tep(f, f"{hits[0].name} · {f.stem}") for f in files)
        bao_zalo.gui(f"📨 Gửi lại {hits[0].name}: {ok}/{len(files)} tệp đã gửi.")
        ghi_nhat_ky({"lenh": "gui_lai", "ket_qua": f"{ok}/{len(files)} tệp", "tap": hits[0].name})
    threading.Thread(target=_send, daemon=True).start()
    return f"📨 Đang gửi lại {len(files)} tệp của {hits[0].name} ({sum(f.stat().st_size for f in files) / 1e6:.0f} MB), mỗi tệp mất chừng 1 phút."


def _newest(p: Path) -> float:
    m = p.stat().st_mtime
    for root, _, files in os.walk(p):
        for f in files:
            try:
                m = max(m, os.stat(os.path.join(root, f)).st_mtime)
            except OSError:
                pass
    return m


def _size(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(os.stat(os.path.join(r, f)).st_size for r, _, fs in os.walk(p) for f in fs if os.path.exists(os.path.join(r, f)))


def _don_candidates() -> list[Path]:
    """Temp folders nobody is using (untouched for 3 h, not tied to a build in progress) and .ban-cu outputs."""
    busy = set()
    for lock in (data() / "kich-ban-cho").glob("*.dang-dung"):
        slug = (_read(lock.with_suffix(".json")).get("meta") or {}).get("slug", "")
        if slug:
            busy.add(slug)
    out = []
    for base in (STUDIO_HOME / "_work", STUDIO_HOME / "_tmp"):
        for p in sorted(base.glob("*")) if base.is_dir() else []:
            if any(b in p.name for b in busy) or time.time() - _newest(p) < 3 * 3600:
                continue
            out.append(p)
    kenh = path_of("output") / "KENH"
    out += sorted(kenh.glob("*/*.ban-cu")) if kenh.is_dir() else []
    return out


def don_o(confirmed: bool = False) -> str:
    free = lambda: shutil.disk_usage(Path.home()).free / 1e9  # noqa: E731
    cands = _don_candidates()
    total = sum(_size(p) for p in cands)
    if not cands:
        return f"🧹 Không có gì để dọn. Ổ máy còn trống {free():.1f} GB."
    if not confirmed:
        names = ", ".join(p.name for p in cands[:8]) + (" …" if len(cands) > 8 else "")
        return dat_cho("don_o", "", f"Xóa {len(cands)} thư mục tạm ({total / 1e9:.2f} GB): {names}. Ổ máy đang trống {free():.1f} GB.")
    before = free()
    for p in cands:
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    return f"🧹 Đã dọn {len(cands)} mục. Ổ máy trống {before:.1f} → {free():.1f} GB."


# ---------------------------------------------------------------- understanding
def _arg_after(t: str, keys: tuple[str, ...]) -> str:
    for k in keys:
        i = t.find(k)
        if i >= 0:
            t = t[i + len(k):]
            break
    return " ".join(w for w in t.split() if w not in FILLER)


def theo_luat(text: str) -> tuple[str, str] | None:
    """Keyword rules first: returns (command, target) or None."""
    o = (text or "").lower()
    t = plain(text)
    if not t:
        return None
    if t.startswith("dong y") or t in {"ok", "oke", "okay", "yes", "co", "xac nhan", "duoc", "dong y nhe"}:
        return ("dong_y", "")
    if t.startswith(("huy", "thoi khong", "cancel")) or t in {"khong", "thoi"}:
        return ("huy", "")
    if t in {"giup", "help", "lenh", "menu"} or t.startswith(("giup", "danh sach lenh")):
        return ("giup", "")
    if t.startswith(("giao viec", "nho agent", "giao cho agent")):
        return ("giao_viec", text.strip())
    if "viec agent" in t or "viec cua agent" in t or t in {"agent", "cac agent"}:
        return ("viec_agent", "")
    if "them de tai" in t or "de tai moi" in t:
        return ("them_de_tai", text.strip())
    if "bo de tai" in t or "xoa de tai" in t:
        return ("bo_de_tai", _arg_after(t, ("bo de tai", "xoa de tai")))
    if "de xuat" in t:
        return ("de_xuat", "")
    if "de tai" in t:
        return ("de_tai", "")
    if "ly do" in t:
        return ("ly_do", _arg_after(t, ("ly do",)))
    if "ra lai" in t or "ra soat lai" in t:
        return ("ra_lai", _arg_after(t, ("ra soat lai", "ra lai")))
    if "khoi dong lai" in t or "restart" in t:
        return ("khoi_dong_lai", re.split(r"khoi dong lai|restart", t, 1)[1])
    if "nhat ky" in t or t.startswith("log "):
        return ("nhat_ky", t)
    if "kiem ban tam" in t or "kiem tra ban tam" in t:
        return ("kiem_ban_tam", "")
    if "dong bo" in t or "chep len nas" in t or "chep nas" in t:
        return ("dong_bo_nas", "")
    if re.search(r"\bnas\b", t):
        return ("nas", "")
    if re.search(r"\b(day|push|sao luu ma)\b", t) and ("git" in t or "ma" in t.split() or "push" in t):
        return ("day_git", "")
    if re.search(r"\bgit\b", t):
        return ("git", "")
    if "tai nhac" in t or "them nhac" in t:
        return ("tai_nhac", t)
    if re.search(r"\bnhac\b", t):
        return ("nhac", "")
    if "cac doi" in t or "doi nao" in t:
        return ("cac_doi", "")
    if "doi" in t.split() and (t.startswith(("dung", "tam dung", "nghi")) or "dừng" in o):
        return ("dung_doi", t.split("doi", 1)[1])
    if "doi" in t.split() and t.startswith(("chay", "bat", "mo")):
        return ("chay_doi", t.split("doi", 1)[1])
    if re.search(r"\bnap\b", t):
        return ("nap", "")
    if "gui lai" in t or ("xem lai" in t and _arg_after(t, ("xem lai",))):
        return ("gui_lai", _arg_after(t, ("gui lai", "xem lai")))
    if any(k in t for k in ("don o", "don dep", "don rac", "giai phong")):
        return ("don_o", "")
    if re.match(r"^(bo|xoa|loai) ", t) or "khoi hang" in t:
        return ("bo_tap", _arg_after(t, ("bo ", "xoa ", "loai ")))
    if any(k in t.split() for k in ("chua", "khong", "nao", "may", "bao")) or "xong" in t:  # questions: 'Rome dựng xong chưa'
        if not ("dựng lại" in o or "rebuild" in t):
            return ("tinh_hinh", "")
    if "dựng lại" in o or "dựng mới lại" in o or "rebuild" in t:
        return ("dung_lai", _arg_after(t, ("dung lai", "dung moi lai", "rebuild")))
    if t.startswith("dung lai") and _arg_after(t, ("dung lai",)) and "tap" in t.split():  # no accents: 'dung lai tap X'
        return ("dung_lai", _arg_after(t, ("dung lai",)))
    if "dừng" in o or t.startswith(("dung", "stop", "tam dung", "nghi")):
        return ("dung", "")
    if t.startswith(("chay", "run", "tiep tuc", "cho chay")):
        return ("chay", "")
    if any(k in t for k in ("moi nhat", "latest", "tap moi")):
        return ("moi_nhat", "")
    if any(k in t for k in ("tinh hinh", "status", "bao cao", "tien do", "bao nhieu", "con may")):
        return ("tinh_hinh", "")
    return None


LLM_PROMPT = """Phân loại tin nhắn của anh chủ kênh YouTube thành MỘT lệnh trong danh sách:
nap = nạp thêm kịch bản vào hàng chờ
tinh_hinh = hỏi tình hình, tiến độ, còn bao nhiêu tập
moi_nhat = xem tập mới nhất
dung = tạm dừng dây chuyền
chay = cho chạy tiếp
dung_lai = dựng lại một tập đã làm (cần tên tập)
bo_tap = bỏ một tập khỏi hàng chờ (cần tên tập)
gui_lai = gửi lại hoặc xem lại video của một tập cụ thể (cần tên tập)
don_o = dọn ổ đĩa máy
de_tai = xem danh sách đề tài
de_xuat = nhờ máy đề xuất đề tài mới
ly_do = hỏi vì sao một tập bị tạm dừng (cần tên tập)
ra_lai = cho một tập bị tạm dừng rà hình lại (cần tên tập)
cac_doi = xem các đội (viết, tải cảnh, dựng, tự sửa) đang chạy không
nhat_ky = xem nhật ký một đội (tap = tên đội: viet, tai, dung, sua)
dung_doi = dừng riêng một đội (tap = viet, tai hoặc dung)
chay_doi = cho riêng một đội chạy lại (tap = viet, tai hoặc dung)
khoi_dong_lai = khởi động lại một đội (tap = viet, tai, dung, sua)
nas = hỏi tình trạng NAS, bản tạm, ổ đĩa
kiem_ban_tam = kiểm bản tạm trên Mac đã có đủ trên NAS chưa
dong_bo_nas = chép bản tạm lên NAS
git = hỏi tình trạng mã nguồn, Git
day_git = đẩy mã lên GitHub
nhac = xem nhạc nền đang có
tai_nhac = tải thêm nhạc nền (tap = tâm trạng: calm, epic, dramatic, mystery, warm, world, corporate, upbeat, energetic, neutral)
giao_viec = giao một việc cần AI làm: viết kịch bản, nghiên cứu, SEO, ảnh bìa, kiểm tập, sửa lỗi hệ thống (tap = nội dung việc)
viec_agent = xem các việc đã giao cho agent
hoi = câu hỏi hoặc trò chuyện khác, không phải lệnh
Chỉ trả về JSON: {"lenh": "<tên lệnh>", "tap": "<tên tập hoặc rỗng>"}
Tin nhắn: """


def theo_may(text: str) -> tuple[str, str] | None:
    """Local qwen3:8b only reads the sentence; it never runs anything (an action still needs 'đồng ý')."""
    try:
        r = requests.post("http://127.0.0.1:11434/api/chat", timeout=75, json={
            "model": os.environ.get("LOCAL_MODEL", "qwen3:8b"), "stream": False, "think": False, "format": "json",
            "options": {"temperature": 0, "num_predict": 80},
            "messages": [{"role": "user", "content": LLM_PROMPT + text[:500]}]}).json()
        d = json.loads(r["message"]["content"])
        lenh = str(d.get("lenh", "")).strip()
        tap = plain(str(d.get("tap", "")))[:60]
        if lenh in ACTIONS | READ_ONLY:
            return (lenh, tap)
    except Exception:  # noqa: BLE001
        return None
    return None


MO_TA = {"nap": "nạp kịch bản mới vào hàng chờ", "dung": "tạm dừng dây chuyền", "chay": "cho dây chuyền chạy tiếp",
         "gui_lai": "gửi lại video tập {}", "dung_lai": "dựng lại tập {}", "bo_tap": "bỏ tập {} khỏi hàng",
         "don_o": "dọn ổ máy", "de_xuat": "đề xuất đề tài mới", "ra_lai": "rà hình lại tập {}",
         "dung_doi": "dừng đội {}", "chay_doi": "cho đội {} chạy lại", "bo_de_tai": "bỏ đề tài {}",
         "khoi_dong_lai": "khởi động lại đội {}", "dong_bo_nas": "chép bản tạm lên NAS",
         "day_git": "đẩy mã lên GitHub", "tai_nhac": "tải nhạc {}", "giao_viec": "giao việc cho agent: {}"}


def chay_lenh(lenh: str, arg: str, status_fn, latest_fn) -> str:
    if lenh == "giup":
        return HELP
    if lenh == "tinh_hinh":
        return status_fn()
    if lenh == "moi_nhat":
        return latest_fn()
    if lenh == "nap":
        return nap()
    if lenh == "dung":
        return dung()
    if lenh == "chay":
        return chay()
    if lenh == "gui_lai":
        return gui_lai(arg)
    if lenh == "dung_lai":
        return dung_lai(arg)
    if lenh == "bo_tap":
        return bo_tap(arg)
    if lenh == "don_o":
        return don_o()
    simple = {"viec_agent": viec_agent, "de_tai": de_tai, "de_xuat": de_xuat, "cac_doi": cac_doi, "nas": nas, "kiem_ban_tam": kiem_ban_tam,
              "dong_bo_nas": dong_bo_nas, "git": git_tinh_trang, "day_git": day_git, "nhac": nhac}
    if lenh in simple:
        return simple[lenh]()
    with_arg = {"them_de_tai": them_de_tai, "bo_de_tai": bo_de_tai, "ly_do": ly_do, "ra_lai": ra_lai,
                "khoi_dong_lai": khoi_dong_lai, "nhat_ky": nhat_ky, "tai_nhac": tai_nhac, "giao_viec": giao_viec, "dung_doi": dung_doi, "chay_doi": chay_doi}
    if lenh in with_arg:
        return with_arg[lenh](arg)
    return HELP


CAU_HOI = re.compile(r"\b(chua|khong|nao|sao|gi|bao gio|bao lau|bao nhieu|may gio|con may|the nao|duoc khong|co phai|o dau|"
                     r"khi nao|tai sao|vi sao|ra sao|hay chua|xong chua)\b")
DIRECT = {"dong_y", "huy", "giup", "giao_viec"}  # always handled by the fixed table, never re-read by a model


def la_cau_hoi(text: str) -> bool:
    return "?" in (text or "") or bool(CAU_HOI.search(plain(text)))


def _arg_y_dinh(lenh: str, text: str, tap: str) -> str:
    """Target for a command the intent model picked: the keyword rule's own target when it agrees, else the model's."""
    rule = theo_luat(text)
    if rule and rule[0] == lenh and rule[1].strip():
        return rule[1]
    if lenh == "giao_viec":
        return text.strip()
    if lenh in ("dung_doi", "chay_doi", "khoi_dong_lai", "nhat_ky") and not tap:
        t = plain(text)
        return t.split("doi", 1)[1] if " doi " in f" {t} " else ""
    return plain(tap)[:60]


def xu_ly(text: str, status_fn, latest_fn) -> str | None:
    """Reply for anh's message. Questions and sentences that are not fixed commands go to tools/hieu_cau_hoi.py
    (intent → facts → focused answer, free models only); a change it detects still waits for 'đồng ý'."""
    rule = theo_luat(text)
    src = "luat"
    if rule is None or (rule[0] not in DIRECT and la_cau_hoi(text)):
        try:
            import hieu_cau_hoi
            d = hieu_cau_hoi.tra_loi(text)
        except Exception as e:  # noqa: BLE001  (never lose a message: fall back to the keyword rule / old Q&A)
            d = None
            ghi_nhat_ky({"tin": text[:300], "lenh": "hieu_cau_hoi_loi", "ket_qua": f"{type(e).__name__}: {str(e)[:200]}"})
        if d is None:
            if rule is None:
                return None
        elif d["loai"] == "lenh" and d.get("lenh") in ACTIONS | READ_ONLY:
            rule, src = (d["lenh"], _arg_y_dinh(d["lenh"], text, d.get("tap", ""))), "y-dinh:" + d.get("nguon", "?")
        else:
            reply = d.get("tra_loi") or hieu_cau_hoi.CHUA_LAM_DUOC
            ghi_nhat_ky({"tin": text[:300], "lenh": "hoi:" + d["loai"], "chu_de": d.get("chu_de"), "doi_tuong": d.get("tap", ""),
                         "nguon": f"{d.get('nguon')}/{d.get('nguon_tra_loi', '-')}", "ket_qua": reply[:400]})
            return reply
    lenh, arg = rule
    try:
        if lenh == "dong_y":
            p = lay_cho()
            xoa_cho()
            if not p:
                reply = "Không có lệnh nào đang chờ xác nhận."
            elif time.time() > p["het_han"]:
                reply = "Lệnh đã quá 5 phút nên em hủy. Anh nhắn lại lệnh nhé."
            elif p["lenh"] == "dung_lai":
                reply = dung_lai("", True, p["target"])
            elif p["lenh"] == "bo_tap":
                reply = bo_tap("", True, p["target"])
            elif p["lenh"] == "don_o":
                reply = don_o(True)
            elif p["lenh"] == "dong_bo_nas":
                reply = dong_bo_nas(True)
            elif p["lenh"] == "day_git":
                reply = day_git(True)
            elif p["lenh"] == "bo_de_tai":
                reply = bo_de_tai("", True, p["target"])
            elif p["lenh"] == "khoi_dong_lai":
                reply = khoi_dong_lai("", True, p["target"])
            else:  # a command the local model proposed, now confirmed by anh
                reply = chay_lenh(p["lenh"], p["target"], status_fn, latest_fn)
            lenh = f"dong_y:{p['lenh'] if p else '-'}"
        elif lenh == "huy":
            p = lay_cho()
            xoa_cho()
            reply = f"Đã hủy lệnh: {p['mo_ta']}" if p else "Không có lệnh nào đang chờ."
        elif src != "luat" and lenh in ACTIONS:  # a model read the sentence: never act before anh types 'đồng ý'
            reply = dat_cho(lenh, arg, "Em hiểu là anh muốn " + MO_TA[lenh].format(arg or "?") + ".")
        elif lenh == "chay_doi" and _team(arg) == "writer":  # the writer spends Gemini quota and adds new topics
            reply = dat_cho("chay_doi", "viet", "Bật lại đội viết kịch bản (chạy bằng mô hình trên Mac mini: tìm thông tin → viết → chấm 10 mục, chưa đủ 9/10 tự viết lại).")
        else:
            reply = chay_lenh(lenh, arg, status_fn, latest_fn)
    except Exception as e:  # noqa: BLE001
        reply = f"❌ Lệnh lỗi, em chưa làm xong: {type(e).__name__}: {str(e)[:200]}"
    owner = OWNER.get(lenh.split(":")[-1])
    if owner and not reply.startswith("⚠️"):
        reply = f"[{AGENT_VI.get(owner, owner)}] {reply}"
    ghi_nhat_ky({"tin": text[:300], "lenh": lenh, "agent": owner, "doi_tuong": arg[:200], "nguon": src, "ket_qua": reply[:400]})
    return reply


# ---------------------------------------------------------------- group 2: topics, scripts, teams
TEAMS = {"viet": "writer", "tai": "fetcher", "dung": "builder", "sua": "fixer", "tu sua": "fixer", "xem": "xem"}
TEAM_VI = {"writer": "đội viết", "fetcher": "đội tải cảnh", "builder": "đội dựng", "fixer": "đội tự sửa", "xem": "trang xem video"}
TOPIC_OPEN = (None, "", "cho")


def _team(arg: str) -> str | None:
    a = plain(arg).replace("doi ", "").strip()
    for k in sorted(TEAMS, key=len, reverse=True):
        if a.startswith(k) or a.endswith(k) or f" {k}" in f" {a}":
            return TEAMS[k]
    return None


def _topics() -> tuple[Path, list]:
    f = data() / "de-tai.json"
    return f, json.loads(f.read_text(encoding="utf-8"))


def de_tai() -> str:
    _, ts = _topics()
    from collections import Counter
    c = Counter(str(t.get("trang_thai") or "cho").split("-1")[0].split("-2")[0] for t in ts)
    waiting = [f"{t['place']} ({t['channel']})" for t in ts if t.get("trang_thai") in TOPIC_OPEN]
    writing = [t["place"] for t in ts if str(t.get("trang_thai", "")).startswith("dang-viet")]
    return (f"🗒 Đề tài: {len(ts)} cái · " + ", ".join(f"{k}: {v}" for k, v in c.most_common()) +
            f"\nĐang viết: {', '.join(writing) or 'không'}\nChờ viết ({len(waiting)}): {', '.join(waiting) or 'không'}")


def _channels_en() -> list[str]:
    sys.path.insert(0, str(ROOT / "tools"))
    from day_chuyen import CHANNELS
    return list(CHANNELS)


def them_de_tai(text: str) -> str:
    """'thêm đề tài <Nơi> kênh <kênh> [góc <góc nhìn>]'. The writer counts real clips itself before writing."""
    m = re.search(r"đề tài\s+(.+?)\s+(?:kênh|kenh)\s+(.+?)(?:\s+(?:góc|goc)\s+(.+))?$", text.strip(), re.I | re.S) or \
        re.search(r"de tai\s+(.+?)\s+kenh\s+(.+?)(?:\s+goc\s+(.+))?$", text.strip(), re.I | re.S)
    chans = _channels_en()
    if not m:
        return ("Anh nhắn theo mẫu: 'thêm đề tài Kyoto kênh before-you-visit góc 10 điều nên biết trước khi đến'.\n"
                f"Kênh: {', '.join(chans)}")
    place, ch_raw, angle = m.group(1).strip(" ,.:"), plain(m.group(2)).replace(" ", "-"), (m.group(3) or "").strip()
    ch = next((c for c in chans if c == ch_raw or c.replace("-", "") == ch_raw.replace("-", "")), None)
    if not ch:
        return f"Không có kênh '{m.group(2)}'. Kênh: {', '.join(chans)}"
    if not (2 <= len(place) <= 60) or not re.search(r"[A-Za-zÀ-ỹ]", place):
        return "Tên nơi không hợp lệ (2–60 ký tự)."
    if len(angle) > 200:
        return "Góc nhìn dài quá (tối đa 200 ký tự)."
    from de_xuat_de_tai import PREFIX
    tid = f"{PREFIX.get(ch, 'x')}-{re.sub(r'[^a-z0-9]+', '-', plain(place)).strip('-')}"
    f, ts = _topics()
    if any(t["id"] == tid or (t["place"].lower() == place.lower() and t["channel"] == ch) for t in ts):
        return f"Đề tài {place} trên kênh {ch} đã có rồi."
    ts.append({"id": tid, "channel": ch, "place": place, "country": "",
               "angle": angle or f"what every visitor should know about {place}", "trang_thai": "cho",
               "nguon": "anh-zalo", "them_luc": now()})
    f.write_text(json.dumps(ts, ensure_ascii=False, indent=1), encoding="utf-8")
    waiting = sum(1 for t in ts if t.get("trang_thai") in TOPIC_OPEN)
    return f"➕ Đã thêm đề tài {place} · kênh {ch}{' · góc: ' + angle if angle else ''}. Hàng chờ viết có {waiting} đề tài; đội viết sẽ đếm cảnh thật trước khi viết."


def bo_de_tai(arg: str, confirmed: bool = False, target: str = "") -> str:
    f, ts = _topics()
    if confirmed:
        for t in ts:
            if t["id"] == target:
                t["trang_thai"] = "bo-qua"
                t["bo_luc"] = now()
                f.write_text(json.dumps(ts, ensure_ascii=False, indent=1), encoding="utf-8")
                return f"🗑 Đã bỏ đề tài {t['place']} (đánh dấu bo-qua, vẫn còn trong danh sách)."
        return "Không còn thấy đề tài này."
    toks = [w for w in plain(arg).split() if w not in FILLER | {"de", "tai"}]
    hits = [t for t in ts if toks and all(w in plain(t["id"].replace("-", " ") + " " + t["place"]) for w in toks)
            and t.get("trang_thai") in TOPIC_OPEN]
    if not hits:
        return f"Không thấy đề tài đang chờ viết nào khớp '{arg}'."
    if len(hits) > 1:
        return "Có nhiều đề tài khớp: " + ", ".join(t["id"] for t in hits[:8])
    return dat_cho("bo_de_tai", hits[0]["id"], f"Bỏ đề tài {hits[0]['place']} ({hits[0]['channel']}) khỏi hàng chờ viết.")


def de_xuat() -> str:
    import subprocess
    if "de_xuat_de_tai" in subprocess.run(["/bin/ps", "-axo", "command="], capture_output=True, text=True).stdout:
        return "💡 Đội tự sửa đang đề xuất đề tài rồi (khi hàng chờ viết dưới 10); xong sẽ có trong 'đề tài'."

    def _run():
        from studio import bao_zalo
        try:
            sys.path.insert(0, str(ROOT / "tools"))
            from studio.common import load_env
            load_env()
            from de_xuat_de_tai import propose
            got = propose(1)
            bao_zalo.gui(f"💡 Đề xuất xong: thêm {len(got)} đề tài: " + ", ".join(f"{t['place']} ({t['channel']})" for t in got)
                         if got else "💡 Đề xuất xong nhưng chưa thêm được đề tài nào (Gemini hết lượt hoặc nơi thiếu cảnh thật).")
        except BaseException as e:  # noqa: BLE001
            bao_zalo.gui(f"💡 Đề xuất đề tài lỗi: {type(e).__name__}: {str(e)[:150]}")
    threading.Thread(target=_run, daemon=True).start()
    return "💡 Em đang nhờ Gemini đề xuất mỗi kênh 1 đề tài và đếm cảnh thật; xong em nhắn (vài phút)."


def ly_do(arg: str) -> str:
    hits = tim(arg, [data() / "kich-ban-tam-dung"])
    if not hits:
        return f"Không thấy tập tạm dừng nào khớp '{arg}'. Tập tạm dừng: " + \
            (", ".join(_ten(p) for p in sorted((data() / "kich-ban-tam-dung").glob("*.json"))) or "không có")
    out = []
    for h in hits[:4]:
        f = h.with_name(h.stem + ".LY-DO.txt")
        out.append(f"• {_ten(h)}: {f.read_text(encoding='utf-8').strip()[:300] if f.exists() else 'không ghi lý do'}")
    return "🔎 Lý do tạm dừng:\n" + "\n".join(out)


def ra_lai(arg: str) -> str:
    if not arg:
        return "Anh ghi tên tập cần rà lại, ví dụ: 'rà lại tập Vienna'."
    hits = tim(arg, [data() / "kich-ban-tam-dung"])
    if not hits:
        return f"Không thấy tập tạm dừng nào khớp '{arg}'."
    if len(hits) > 1:
        return _nhieu(hits)
    h = hits[0]
    review = data() / "kich-ban-ra-soat"
    for ext in SIDECARS:
        h.with_suffix(ext).unlink(missing_ok=True)
    h.with_name(h.stem + ".LY-DO.txt").unlink(missing_ok=True)
    shutil.move(str(h), review / h.name)
    return f"🔁 Đã đưa {_ten(h)} về hàng rà hình; đội tải sẽ rà lại trong ~1 phút (kho cảnh có thể đã khác lần trước)."


def _team_pids(role: str) -> tuple[int | None, list[int]]:
    import subprocess
    out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout.splitlines()
    rows = [ln.split(None, 2) for ln in out if ln.strip()]
    svc = next((int(r[0]) for r in rows if len(r) == 3 and r[2].rstrip().endswith(f"tools/dich_vu.sh {role}")), None)
    kids = [int(r[0]) for r in rows if svc and len(r) == 3 and int(r[1]) == svc]
    return svc, kids


def cac_doi() -> str:
    lines = []
    for role, vi in TEAM_VI.items():
        svc, kids = _team_pids(role)
        flag = (data() / f"DUNG-{role}.flag").exists()
        st = "TẮT" if not svc else ("tạm dừng" if flag or (data() / "DUNG.flag").exists() else "đang chạy")
        lines.append(f"• {vi} ({role}): {st}")
    return "👷 Các đội:\n" + "\n".join(lines)


def dung_doi(arg: str) -> str:
    role = _team(arg)
    if role not in ("writer", "fetcher", "builder"):
        return "Dừng được: đội viết, đội tải, đội dựng. Ví dụ: 'dừng đội viết'."
    (data() / f"DUNG-{role}.flag").write_text(f"{now()} anh tạm dừng qua Zalo\n", encoding="utf-8")
    return f"⏸ Đã dừng {TEAM_VI[role]}: làm xong việc đang dở rồi nghỉ. Nhắn 'chạy {TEAM_VI[role]}' để chạy lại."


def chay_doi(arg: str) -> str:
    role = _team(arg)
    if role not in ("writer", "fetcher", "builder"):
        return "Chạy lại được: đội viết, đội tải, đội dựng. Ví dụ: 'chạy đội viết'."
    f = data() / f"DUNG-{role}.flag"
    had = f.exists()
    f.unlink(missing_ok=True)
    return f"▶️ {TEAM_VI[role]}: {'đã gỡ cờ dừng, chạy tiếp' if had else 'không bị dừng, vẫn chạy'}."


def khoi_dong_lai(arg: str, confirmed: bool = False, target: str = "") -> str:
    role = target or _team(arg)
    if role not in TEAM_VI:
        return "Khởi động lại được: đội viết, tải, dựng, tự sửa, trang xem. Ví dụ: 'khởi động lại đội tải'."
    svc, kids = _team_pids(role)
    if not confirmed:
        busy = " Đội dựng đang dựng dở sẽ phải dựng lại tập đó." if role == "builder" and list((data() / "kich-ban-cho").glob("*.dang-dung")) else ""
        return dat_cho("khoi_dong_lai", role, f"Khởi động lại {TEAM_VI[role]} (dừng tiến trình đang chạy, máy tự bật lại sau ~10 giây).{busy}")
    import signal
    if not svc:
        import subprocess
        subprocess.Popen(["/bin/bash", str(ROOT / "tools" / "dich_vu.sh"), role], cwd=ROOT, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"🔄 {TEAM_VI[role]} đang tắt, em đã bật lại."
    for pid in kids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    low = shutil.disk_usage(Path.home()).free / 1e9 < 12 and role in ("writer", "fetcher", "builder")
    return (f"🔄 Đã khởi động lại {TEAM_VI[role]} ({len(kids)} tiến trình), máy tự bật lại sau ~10 giây."
            + (" Lưu ý: ổ máy dưới 12 GB nên đội này sẽ chờ tới khi ổ trống lại." if low else ""))


LOG_OF = {"writer": "writer.out", "fetcher": "fetcher.out", "builder": "builder.out", "fixer": "fixer.out", "xem": "xem.out"}


def nhat_ky(arg: str) -> str:
    role = _team(arg)
    if not role:
        return "Anh ghi đội: 'nhật ký đội viết' (viết, tải, dựng, tự sửa)."
    f = LOGS / LOG_OF[role]
    if not f.exists():
        return f"Chưa có nhật ký {TEAM_VI[role]}."
    with f.open("rb") as fh:
        fh.seek(max(0, f.stat().st_size - 6000))
        tail = fh.read().decode("utf-8", "ignore").splitlines()[-10:]
    tail = [re.sub(r"(key|token|KEY|TOKEN)=\S+", r"\1=***", ln)[:160] for ln in tail]
    return f"📜 {TEAM_VI[role]}, 10 dòng cuối:\n" + "\n".join(tail)


# ---------------------------------------------------------------- group 3: NAS, Git, music
NAS_ROOT = du_an.NAS
TAM_NAS = du_an.LOCAL
RUN_REPO = ROOT.parent
OPS_REPO = Path.home() / "Documents" / "youtube-channel-ops"
OPS_BRANCH = "may/day-chuyen-tu-dong"
MOODS = {"calm": "piano", "epic": "cinematic", "dramatic": "orchestra", "mystery": "ambient", "warm": "acoustic guitar",
         "world": "world music", "corporate": "background music", "upbeat": "upbeat instrumental",
         "energetic": "rock instrumental", "neutral": "soft instrumental"}


def _sh(cmd: list[str], timeout: int = 60, cwd: Path | None = None) -> tuple[int, str]:
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, "quá thời gian"


def _running(pattern: str) -> bool:
    return pattern in _sh(["/bin/ps", "-axo", "command="])[1]


def nas() -> str:
    from studio.goc import nas_ok
    up = nas_ok(timeout=8)
    d, o = (ROOT / "data").resolve(), (ROOT / "output").resolve()
    where = lambda p: "NAS" if str(p).startswith(str(du_an.NAS_MOUNT)) else "bản tạm trên Mac"  # noqa: E731
    rc, du = _sh(["/usr/bin/du", "-sh", str(TAM_NAS)], 120)
    nas_free = shutil.disk_usage(du_an.NAS_MOUNT).free / 1e12 if up else 0
    return (f"🗄 NAS NAS_DATA: {'đang gắn' if up else 'MẤT KẾT NỐI'}" + (f", trống {nas_free:.1f} TB" if up else "") +
            f"\nDữ liệu đang ở: {where(d)} · Đầu ra đang ở: {where(o)}"
            f"\nBản tạm tam-nas: {du.split()[0] if rc == 0 and du else '?'} · Ổ Mac trống {shutil.disk_usage(Path.home()).free / 1e9:.1f} GB"
            + ("\nĐang chép lên NAS." if _running("rsync -a --update") else ""))


def _diff_tam() -> tuple[int, int, list[str]]:
    missing, checked, ex = 0, 0, []
    for root, _, files in os.walk(TAM_NAS):
        for f in files:
            src = Path(root) / f
            dst = NAS_ROOT / src.relative_to(TAM_NAS)
            checked += 1
            try:
                if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                    missing += 1
                    if len(ex) < 5:
                        ex.append(str(src.relative_to(TAM_NAS)))
            except OSError:
                missing += 1
    return checked, missing, ex


def kiem_ban_tam() -> str:
    from studio.goc import nas_ok
    if not nas_ok(timeout=8):
        return "NAS đang mất kết nối nên chưa kiểm được."

    def _run():
        from studio import bao_zalo
        n, miss, ex = _diff_tam()
        bao_zalo.gui(f"🔍 Kiểm bản tạm: {n} tệp, {miss} tệp chưa có (hoặc khác cỡ) trên NAS." +
                     (" Ví dụ: " + "; ".join(ex) if ex else " Bản tạm đã có đủ trên NAS."))
        ghi_nhat_ky({"lenh": "kiem_ban_tam", "ket_qua": f"{n} tệp, thiếu {miss}"})
    threading.Thread(target=_run, daemon=True).start()
    return "🔍 Em đang so từng tệp bản tạm với NAS (chỉ đọc, vài phút); xong em nhắn."


def dong_bo_nas(confirmed: bool = False) -> str:
    from studio.goc import nas_ok
    if not nas_ok(timeout=8):
        return "NAS đang mất kết nối nên chưa chép được."
    if _running("rsync -a --update"):
        return "Đang có một lần chép lên NAS chạy rồi."
    if not confirmed:
        return dat_cho("dong_bo_nas", "", "Chép bản tạm tam-nas lên NAS (chỉ thêm và cập nhật tệp cũ hơn, không xóa gì trên NAS). Có thể mất nhiều giờ.")

    def _run():
        from studio import bao_zalo
        rc, out = _sh(["/usr/bin/rsync", "-a", "--update", f"{TAM_NAS}/", f"{NAS_ROOT}/"], 6 * 3600)
        bao_zalo.gui(f"🗄 Chép lên NAS {'xong' if rc == 0 else f'lỗi (mã {rc})'}. " + ("" if rc == 0 else out[-300:]))
        ghi_nhat_ky({"lenh": "dong_bo_nas", "ket_qua": f"rc={rc}"})
    threading.Thread(target=_run, daemon=True).start()
    return "🗄 Đã bắt đầu chép bản tạm lên NAS; xong em nhắn. Bản tạm vẫn giữ nguyên trên Mac."


def git_tinh_trang() -> str:
    _, br = _sh(["git", "branch", "--show-current"], cwd=RUN_REPO)
    _, last = _sh(["git", "log", "-1", "--format=%h %cr: %s"], cwd=RUN_REPO)
    _, dirty = _sh(["git", "status", "--porcelain", "--untracked-files=no"], cwd=RUN_REPO)
    _, head = _sh(["git", "rev-parse", "HEAD"], cwd=RUN_REPO)
    _sh(["git", "fetch", "-q", "origin", OPS_BRANCH], 60, OPS_REPO)
    rc, remote = _sh(["git", "rev-parse", f"origin/{OPS_BRANCH}"], cwd=OPS_REPO)
    pushed = "chưa có nhánh trên GitHub" if rc else ("đã khớp" if remote == head else "GitHub đang cũ hơn máy")
    return (f"🌿 Mã đang chạy: nhánh {br}, commit mới nhất {last[:120]}\n"
            f"Tệp sửa chưa commit: {len([l for l in dirty.splitlines() if l.strip()])}\n"
            f"GitHub youtube-channel-ops ({OPS_BRANCH}): {pushed}")


def day_git(confirmed: bool = False) -> str:
    """Push the committed running code to the private repo branch OPS_BRANCH (fast-forward only, secrets scan first)."""
    _, tracked = _sh(["git", "ls-files"], cwd=RUN_REPO)
    if any(re.search(r"(^|/)\.env$|khoa|\.pem$|token", f, re.I) for f in tracked.splitlines()):
        return "❌ Em không đẩy: trong mã có tệp trông như khóa bí mật. Anh nhắn trong dự án Claude để kiểm."
    if not confirmed:
        return dat_cho("day_git", "", f"Đẩy mã đang chạy (đã commit) lên GitHub riêng tư youtube-channel-ops, nhánh {OPS_BRANCH}.")
    rc, out = _sh(["git", "fetch", "-q", str(RUN_REPO), "HEAD"], 120, OPS_REPO)
    if rc:
        return f"❌ Lấy mã lỗi: {out[-200:]}"
    _, new = _sh(["git", "rev-parse", "FETCH_HEAD"], cwd=OPS_REPO)
    _, added = _sh(["git", "log", "-p", "--format=", f"origin/main..{new}"], 120, OPS_REPO)
    if re.search(r"^\+.*(API_KEY|BOT_TOKEN|SECRET)\s*=\s*['\"]?[A-Za-z0-9_\-]{16,}", added, re.M):
        return "❌ Em không đẩy: thay đổi có dòng giống khóa bí mật."
    rc, out = _sh(["git", "push", "origin", f"{new}:refs/heads/{OPS_BRANCH}"], 180, OPS_REPO)
    if rc:
        return f"❌ Đẩy lỗi (em không ép đè): {out[-250:]}"
    return f"🌿 Đã đẩy {new[:7]} lên GitHub youtube-channel-ops, nhánh {OPS_BRANCH}."


def nhac() -> str:
    lines = []
    for label, base in (("NAS", NAS_ROOT / "02_NHAC_NEN"), ("Mac", ROOT / "assets" / "music")):
        try:
            cnt = {d.name: len(list(d.glob("*.mp3"))) for d in sorted(base.iterdir()) if d.is_dir()}
            lines.append(f"{label}: " + ", ".join(f"{k} {v}" for k, v in cnt.items()))
        except OSError:
            lines.append(f"{label}: không đọc được")
    return "🎵 Nhạc nền theo tâm trạng:\n" + "\n".join(lines) + f"\nTải thêm: 'tải nhạc <{'/'.join(MOODS)}>'"


def tai_nhac(arg: str) -> str:
    mood = next((m for m in MOODS if m in plain(arg).split()), None)
    if not mood:
        return f"Anh ghi tâm trạng: {', '.join(MOODS)}. Ví dụ: 'tải nhạc calm'."
    base = path_of("music")

    def _run():
        import urllib.parse
        from studio import bao_zalo
        got = []
        try:
            d = requests.get("https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode(
                {"q": MOODS[mood], "license": "cc0,by", "category": "music", "page_size": 20}),
                headers={"User-Agent": "dia-danh-studio/1.0"}, timeout=60).json()
            (base / mood).mkdir(parents=True, exist_ok=True)
            have = {p.name for p in (base / mood).glob("*.mp3")}
            for r in d.get("results", []):
                dur = (r.get("duration") or 0) / 1000
                name = re.sub(r"[^a-z0-9]+", "-", (r.get("title") or "track").lower()).strip("-")[:40] + ".mp3"
                if not (90 <= dur <= 400) or not r.get("url") or name in have or len(got) >= 3:
                    continue
                blob = requests.get(r["url"], headers={"User-Agent": "dia-danh-studio/1.0"}, timeout=120).content
                if len(blob) < 200_000:
                    continue
                (base / mood / name).write_bytes(blob)
                with (base / "GHI-CONG-NHAC.txt").open("a", encoding="utf-8") as fh:
                    fh.write(f"{mood}/{name} | \"{r.get('title')}\" by {r.get('creator')} | CC {str(r.get('license')).upper()} "
                             f"{r.get('license_version')} | {r.get('foreign_landing_url')}\n")
                got.append(name)
            bao_zalo.gui(f"🎵 Tải nhạc {mood}: thêm {len(got)} bài (CC0/CC BY, đã ghi công): {', '.join(got) or 'không có bài mới hợp lệ'}")
        except Exception as e:  # noqa: BLE001
            bao_zalo.gui(f"🎵 Tải nhạc {mood} lỗi: {type(e).__name__}: {str(e)[:150]}")
        ghi_nhat_ky({"lenh": "tai_nhac", "ket_qua": f"{mood}: {len(got)} bài"})
    threading.Thread(target=_run, daemon=True).start()
    return f"🎵 Em đang tải tối đa 3 bài '{mood}' có giấy phép CC0/CC BY từ Openverse vào {base / mood}; xong em nhắn."


# ---------------------------------------------------------------- bot = head of the train: commands → agents → report
# Every fixed command is owned by one agency agent (anh 17/12: Zalo bot gives the order, agents share out the work,
# the bot reports back). Python executors do the work for free; work that needs an AI agent becomes a ticket.
OWNER = {
    "nap": "dd-pipeline-orchestrator", "dung": "dd-pipeline-orchestrator", "chay": "dd-pipeline-orchestrator",
    "bo_tap": "dd-pipeline-orchestrator", "dung_lai": "dd-pipeline-orchestrator", "dung_doi": "dd-pipeline-orchestrator",
    "chay_doi": "dd-pipeline-orchestrator", "tinh_hinh": "dd-daily-brief", "moi_nhat": "dd-daily-brief",
    "gui_lai": "dd-video-qa", "ly_do": "dd-video-qa", "ra_lai": "dd-visual-storyteller",
    "de_tai": "dd-studio-producer", "them_de_tai": "dd-studio-producer", "bo_de_tai": "dd-studio-producer",
    "de_xuat": "dd-trend-researcher", "cac_doi": "dd-ops-maintainer", "nhat_ky": "dd-ops-maintainer",
    "khoi_dong_lai": "dd-ops-maintainer", "don_o": "dd-ops-maintainer", "nas": "dd-ops-maintainer",
    "kiem_ban_tam": "dd-ops-maintainer", "dong_bo_nas": "dd-ops-maintainer", "git": "dd-ops-maintainer",
    "day_git": "dd-ops-maintainer", "nhac": "dd-rights-checker", "tai_nhac": "dd-rights-checker",
    "giao_viec": "dd-pipeline-orchestrator", "viec_agent": "dd-pipeline-orchestrator",
}
AGENT_VI = {
    "dd-pipeline-orchestrator": "Điều phối", "dd-daily-brief": "Báo cáo", "dd-video-qa": "Kiểm tập",
    "dd-visual-storyteller": "Hình ảnh", "dd-studio-producer": "Sản xuất", "dd-trend-researcher": "Đề tài",
    "dd-ops-maintainer": "Vận hành", "dd-rights-checker": "Bản quyền", "dd-narratologist": "Kịch bản",
    "dd-research-synthesist": "Nghiên cứu", "dd-youtube-optimizer": "SEO YouTube", "dd-thumbnail-prompt": "Ảnh bìa",
    "dd-video-editor": "Dựng", "dd-analytics-reporter": "Số liệu", "dd-automation-governor": "Tự động hóa",
    "dd-fact-gate": "Kiểm chứng",
}
ROUTE = [  # keyword in the task → agent that gets the ticket (whole words, first match wins)
    (("tam dung", "ly do", "khong dat", "truot"), "dd-video-qa"),
    (("kich ban", "viet bai", "loi dan"), "dd-narratologist"), (("nghien cuu", "tim hieu", "du kien"), "dd-research-synthesist"),
    (("kiem chung", "so lieu", "nguon"), "dd-fact-gate"), (("seo", "tieu de", "mo ta", "chapter", "the tag"), "dd-youtube-optimizer"),
    (("thumbnail", "anh bia"), "dd-thumbnail-prompt"), (("ban quyen", "giay phep", "nhac"), "dd-rights-checker"),
    (("kiem tap", "loi video", "chat luong", "xem lai tap"), "dd-video-qa"), (("loi he thong", "sua loi", "may", "ma nguon", "he thong", "doi"), "dd-ops-maintainer"),
    (("cat", "nhip", "dung"), "dd-video-editor"), (("de tai", "xu huong", "trend"), "dd-trend-researcher"),
    (("bao cao", "tom tat"), "dd-daily-brief"), (("luot xem", "analytics", "thong ke"), "dd-analytics-reporter"),
    (("tu dong", "automation"), "dd-automation-governor"), (("hinh", "canh", "ban do"), "dd-visual-storyteller"),
]


def viec_dir() -> Path:
    d = data() / "viec-agent"
    for sub in ("cho", "xong", "da-bao"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def giao_viec(text: str) -> str:
    body = re.sub(r"^\s*(giao việc|giao viec|nhờ agent|nho agent|giao cho agent)\s*[:,-]?\s*", "", text.strip(), flags=re.I)
    if len(body) < 8:
        return "Anh ghi rõ việc, ví dụ: 'giao việc: viết kịch bản Kyoto cho kênh before-you-visit'."
    t = plain(body)
    agent = next((a for keys, a in ROUTE if any(re.search(rf"\b{k}\b", t) for k in keys)), "dd-pipeline-orchestrator")
    tid = f"{dt.datetime.now():%Y%m%d-%H%M%S}"
    (viec_dir() / "cho" / f"{tid}_{agent}.md").write_text(
        f"---\nid: {tid}\nagent: {agent}\ngiao_luc: {now()}\nnguon: zalo-anh-tien\n---\n\n# Việc chủ kênh giao\n\n{body[:2000]}\n\n"
        "## Quy tắc\n- Chỉ ghi vào đầu vào hàng chờ (kich-ban-ra-soat, de-tai.json) hoặc báo cáo; không xóa, không đăng YouTube.\n"
        f"- Xong thì ghi kết quả ngắn (tiếng Việt) vào viec-agent/xong/{tid}_{agent}.md; bot Zalo sẽ báo anh.\n",
        encoding="utf-8")
    return (f"📌 Đã giao việc #{tid} cho agent {AGENT_VI.get(agent, agent)} ({agent}).\n"
            "Agent chạy bằng Gemini miễn phí hoặc máy cục bộ (không tốn Claude), chỉ đọc và gợi ý; xong em báo anh ở đây (thường vài phút).")


def viec_agent() -> str:
    d = viec_dir()
    cho = sorted(d.glob("cho/*.md"))
    xong = sorted(d.glob("da-bao/*.md"))[-3:]
    return ("📌 Việc của agent:\nĐang chờ làm (" + str(len(cho)) + "): " +
            (", ".join(f"#{p.stem.split('_')[0]} {AGENT_VI.get(p.stem.split('_', 1)[1], '')}" for p in cho[-8:]) or "không") +
            "\nXong gần đây: " + (", ".join(f"#{p.stem.split('_')[0]}" for p in xong) or "chưa có"))


def bao_viec_xong() -> list[str]:
    """Called from the bot loop: results agents wrote in viec-agent/xong → messages for anh (then moved to da-bao)."""
    out = []
    try:
        d = viec_dir()
    except OSError:
        return out
    for p in sorted(d.glob("xong/*.md")):
        agent = p.stem.split("_", 1)[1] if "_" in p.stem else ""
        txt = p.read_text(encoding="utf-8", errors="ignore").strip()
        out.append(f"✅ Agent {AGENT_VI.get(agent, agent)} xong việc #{p.stem.split('_')[0]}:\n{txt[:1500]}")
        (d / "cho" / p.name).unlink(missing_ok=True)
        shutil.move(str(p), d / "da-bao" / p.name)
        ghi_nhat_ky({"lenh": "bao_viec_xong", "viec": p.stem})
    return out
