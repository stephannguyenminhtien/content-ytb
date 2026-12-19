"""Free-form questions for anh's Zalo bot: understand the intent, then answer exactly what was asked from real data.

anh 17/12/2026: "anh nhắn cái gì phân tích rồi trả lời đúng trọng tâm"; questions not about the system → "không biết".
No Claude tokens: Gemini free (flash-lite) first, then local qwen3:8b / gemma3 (Ollama), then keyword rules.

Steps for one message:
  1. phan_loai(): intent → {"loai": hoi | lenh | chua_lam_duoc | ngoai, "chu_de": [...], "tap": "...", "lenh": "..."}
  2. hoi  → collect ONLY the fact blocks for the topics asked (read-only, every NAS read has a time limit)
          → the model writes a short Vietnamese answer from those facts;
          → a guard rejects any answer that contains a number not present in the facts (no invented numbers);
          → when every model fails or is rejected, the facts themselves are the answer.
  3. lenh → the caller (lenh_zalo.xu_ly) asks anh to confirm with 'đồng ý' before any change.
  4. chua_lam_duoc / ngoai → say so plainly instead of guessing.
This module never changes files, queues, services or settings.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

STATUS_JSON = Path.home() / "DIA_DANH_STUDIO" / "theo-doi" / "trang-thai.json"
GEMINI_MODELS = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest")
LOCAL_MODELS = (os.environ.get("LOCAL_MODEL", "qwen3:8b"), "gemma3:latest")
OLLAMA = "http://127.0.0.1:11434/api/chat"
KHONG_BIET = ("Em không biết. Em chỉ trả lời các câu về hệ thống làm video (đội, hàng dựng, tập, NAS, ổ đĩa, nhật ký, tiến độ, "
              "kịch bản) và về kênh YouTube (số liệu, video, lịch đăng, bản quyền, ý tưởng, tiêu đề, giữ chân người xem).")
NGOAI = Path.home() / "DIA_DANH_STUDIO" / "ngoai"  # channel app helpers: so-lieu-youtube.js, da-dang.json, tu-dang-kenh.py
NODE = str(Path.home() / "opt" / "node" / "bin" / "node")
APP = "http://127.0.0.1:3456"
CHUA_LAM_DUOC = "Việc này em chưa làm được qua Zalo. Anh nhắn trong dự án Claude, hoặc nhắn 'giúp' để xem các lệnh em làm được."

TOPICS = {
    "dang_dung": "tập đang dựng lúc này: phần trăm, bước, giờ dự kiến xong",
    "hang_cho": "hàng chờ: kịch bản chờ dựng, chờ rà hình, bị tạm dừng",
    "tap_xong": "các tập đã xong: hôm nay, gần đây, đạt chuẩn, đã gửi Zalo",
    "tien_do": "tiến độ mục tiêu 100 kịch bản, tốc độ dựng, thời gian trung bình mỗi tập",
    "doi": "các đội (viết, tải cảnh, dựng, tự sửa, bot): đang chạy hay dừng, đang làm gì",
    "nas": "NAS NAS_DATA: có gắn không, dữ liệu đang ở đâu, bản tạm, đồng bộ",
    "o_dia": "dung lượng ổ Mac và ổ NAS",
    "canh_bao": "cảnh báo, lỗi gần đây, tỉ lệ qua cổng",
    "tap": "một tập/kịch bản cụ thể (cần tên tập): đang ở đâu, xong chưa, lý do tạm dừng",
    "de_tai": "danh sách đề tài chờ viết",
    "viec_agent": "việc đã giao cho agent",
    "git": "mã nguồn, Git, GitHub",
    "nhac": "nhạc nền đang có",
    # YouTube channel (anh 19/12: "hỏi về ytb bất kì vấn đề gì đều phân tích và trả lời đúng mục đích câu hỏi")
    "yt_so_lieu": "số liệu kênh YouTube: lượt xem, giờ xem, người đăng ký, theo ngày / 28 ngày / tuần này",
    "yt_video": "video nào trên kênh hiệu quả: nhiều view nhất, ít view, like, bình luận từng video",
    "yt_lich": "lịch đăng: hôm nay/mai đăng gì, đã đăng gì, nhịp dài-short",
    "yt_san_sang": "còn bao nhiêu tập sẵn sàng đăng, tập nào bị chặn và vì sao",
    "yt_ban_quyen": "video bị gỡ, bị chặn, bản quyền, Content ID, trạng thái xử lý video",
    "yt_y_tuong": "ý tưởng đề tài, nên làm video gì tiếp",
    "yt_tieu_de": "tiêu đề, thumbnail, mô tả, thẻ, SEO cho một tập",
    "yt_giu_chan": "giữ chân người xem, vì sao view thấp, cách tăng view",
}
YT_TOPICS = {k for k in TOPICS if k.startswith("yt_")}
YT_ADVICE = {"yt_y_tuong", "yt_tieu_de", "yt_giu_chan"}


# ---------------------------------------------------------------- helpers
def _plain(s: str) -> str:
    import lenh_zalo
    return lenh_zalo.plain(s)


def _gioi_han(fn, seconds: int = 20, default: str = "(NAS chậm, em chưa đọc được phần này)"):
    """Run fn in a thread; a hung NAS read never blocks the answer."""
    out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", fn()), daemon=True)
    th.start()
    th.join(seconds)
    return out.get("r", default)


def _tt() -> dict:
    try:
        return json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- fact blocks (read-only)
def f_dang_dung(tt: dict, _tap: str) -> str:
    rows = tt.get("dang_dung") or []
    if not rows:
        b = next((d for d in tt.get("doi", []) if d.get("role") == "builder"), {})
        return f"Không có tập nào đang dựng. Đội dựng: {b.get('trang_thai', '?')}, việc cuối: {b.get('dang_lam', '?')}."
    out = []
    for r in rows:
        out.append(f"Đang dựng {r.get('slug')}: {r.get('phan_tram')}% (bước {r.get('buoc')}, {r.get('cau_xong')}/{r.get('cau_tong')} câu, "
                   f"{r.get('canh_xong')}/{r.get('canh_tong')} cảnh), bắt đầu {r.get('bat_dau_txt')}, "
                   f"dự kiến xong {r.get('du_kien_txt')} (còn khoảng {r.get('con_lai_phut')} phút, ước tính theo trung bình "
                   f"{r.get('tb_phut')} phút mỗi tập).")
    return "\n".join(out)


def f_hang_cho(tt: dict, _tap: str) -> str:
    k = tt.get("kich_ban") or {}
    tb = (tt.get("tap") or {}).get("tb_phut_moi_tap")
    n = k.get("cho_dung", 0)
    eta = f" Ước tính dựng hết hàng chờ: khoảng {round(n * tb)} phút ({n} tập × {tb} phút)." if tb and n else ""
    return (f"Chờ dựng: {n} kịch bản ({', '.join(k.get('ds_cho_dung', [])) or 'không'}).{eta}\n"
            f"Chờ rà hình: {k.get('cho_ra_soat', 0)}.\n"
            f"Bị tạm dừng: {k.get('tam_dung', 0)} ({', '.join(k.get('ds_tam_dung', [])) or 'không'}).")


def f_tap_xong(tt: dict, _tap: str) -> str:
    t = tt.get("tap") or {}
    import datetime as dt
    today = dt.date.today().isoformat()
    gan = t.get("gan_day") or []
    hom_nay = [g for g in gan if str(g.get("luc", "")).startswith(today)]
    lines = [f"Tổng video đã xong: {t.get('video_xong', '?')}, đạt chuẩn (GỬI ĐƯỢC): {t.get('dat_chuan', '?')}, "
             f"đã gửi Zalo: {t.get('da_gui_zalo', '?')}, xong trong 24 giờ qua: {t.get('trong_24h', '?')}."]
    try:  # today's count from BAO-CAO.md (time-limited: NAS)
        import bot_zalo
        rows = _gioi_han(bot_zalo.report_rows, 15, [])
        if rows:
            hn = [r for r in rows if r[0].startswith(today)]
            lines.append(f"Xong hôm nay ({today}): {len(hn)} tập.")
    except Exception:  # noqa: BLE001
        pass
    if gan:
        lines.append("Gần đây nhất: " + "; ".join(f"{g.get('luc', '')[11:]} {g.get('tap')} ({g.get('kenh')}, dài {g.get('dai')}, "
                                                  f"{g.get('ket_luan')})" for g in gan[:5]) + ".")
    elif not hom_nay:
        lines.append("Chưa có tập nào xong gần đây.")
    return "\n".join(lines)


def f_tien_do(tt: dict, _tap: str) -> str:
    k, t = tt.get("kich_ban") or {}, tt.get("tap") or {}
    return (f"Mục tiêu {k.get('muc_tieu', 100)} kịch bản qua cổng: đã có {k.get('qua_cong', '?')} ({k.get('phan_tram', '?')}%). "
            f"Đã viết {k.get('da_viet', '?')}, đã dựng {k.get('da_dung', '?')}.\n"
            f"Dựng trung bình {t.get('tb_phut_moi_tap', '?')} phút mỗi tập; tốc độ 6 giờ qua {t.get('toc_do_6h', '?')} tập/giờ; "
            f"{t.get('trong_24h', '?')} tập trong 24 giờ.")


def f_doi(tt: dict, _tap: str) -> str:
    lines = [f"{d.get('ten')}: {d.get('trang_thai')}, lần hoạt động cuối {d.get('lan_cuoi_txt', '?')}, việc: {str(d.get('dang_lam', ''))[:140]}"
             for d in tt.get("doi", [])]
    mo = tt.get("canh_bao_mo") or []
    return "\n".join(lines + (["Đang mở: " + " ".join(mo)] if mo else []))


def f_nas(tt: dict, _tap: str) -> str:
    import lenh_zalo
    sync = [f"{d.get('ten')}: {d.get('trang_thai')}, lần cuối {d.get('lan_cuoi_txt', '?')}, việc: {str(d.get('dang_lam', ''))[:160]}"
            for d in tt.get("doi", []) if "NAS" in str(d.get("ten", ""))]
    warn = [w[:200] for w in tt.get("canh_bao_gan_day") or [] if re.search(r"NAS|tạm", w)][-3:]
    return "\n".join(["HIỆN TẠI: " + _gioi_han(lenh_zalo.nas, 40)] + sync +
                     (["Lịch sử cảnh báo NAS (đã xảy ra trước, KHÔNG phải tình trạng hiện tại):"] + warn if warn else []))


def f_o_dia(tt: dict, _tap: str) -> str:
    o = tt.get("o_dia") or {}
    m, n = o.get("mac") or {}, o.get("nas") or {}
    return (f"Ổ Mac: trống {m.get('trong_gb', '?')} GB / {m.get('tong_gb', '?')} GB (đã dùng {m.get('dung_pt', '?')}%). "
            f"Dưới 12 GB các đội tự dừng, dưới 20 GB máy cảnh báo.\n"
            f"Ổ NAS: trống {n.get('trong_gb', '?')} GB / {n.get('tong_gb', '?')} GB (đã dùng {n.get('dung_pt', '?')}%).")


def f_canh_bao(tt: dict, _tap: str) -> str:
    q = tt.get("ti_le_qua_cong") or {}
    warn = tt.get("canh_bao_gan_day") or []
    return ("Cảnh báo gần đây:\n" + ("\n".join(w[:200] for w in warn[-6:]) or "không có") +
            f"\nKịch bản máy viết qua cổng trong {q.get('gio', 24)} giờ: {q.get('dat', '?')}/{q.get('tong', '?')} ({q.get('phan_tram', '?')}%).")


def f_tap(tt: dict, tap: str) -> str:
    if not tap:
        return "Anh chưa ghi tên tập."
    import lenh_zalo as L
    toks = [w for w in _plain(tap).split() if w not in L.FILLER]
    if not toks:
        return "Anh chưa ghi tên tập."
    out = []
    for r in tt.get("dang_dung") or []:
        if all(t in _plain(str(r.get("slug", "")).replace("-", " ")) for t in toks):
            out.append(f"{r.get('slug')} ĐANG DỰNG: {r.get('phan_tram')}%, dự kiến xong {r.get('du_kien_txt')}.")

    def _queues():
        where = {"kich-ban-ra-soat": "chờ rà hình", "kich-ban-cho": "chờ dựng", "kich-ban-da-dung": "đã dựng",
                 "kich-ban-tam-dung": "bị tạm dừng"}
        res = []
        for q, vi in where.items():
            for p in L.tim(tap, [L.data() / q]):
                line = f"Kịch bản {L._ten(p)}: {vi}."
                why = p.with_name(p.stem + ".LY-DO.txt")
                if q == "kich-ban-tam-dung" and why.exists():
                    raw = why.read_text(encoding="utf-8", errors="ignore").strip()
                    raw = re.sub(r"\(\d+,\s*''\),?\s*", "", raw)  # empty (beat, note) pairs from the review gate
                    line += " Lý do: " + raw[:400]
                res.append(line)
        return res
    out += _gioi_han(_queues, 25, ["(NAS chậm, em chưa đọc được hàng kịch bản)"])
    for g in (tt.get("tap") or {}).get("gan_day") or []:
        if all(t in _plain(f"{g.get('tap')} {g.get('kenh')}") for t in toks):
            out.append(f"Video {g.get('tap')} kênh {g.get('kenh')}: xong lúc {g.get('luc')}, dài {g.get('dai')}, {g.get('ket_luan')}.")
    return "\n".join(dict.fromkeys(out)) or f"Không thấy tập nào khớp '{tap}' trong các hàng kịch bản và các tập gần đây."


def f_lenh(name: str):
    def _f(tt: dict, _tap: str) -> str:
        import lenh_zalo as L
        fn = {"de_tai": L.de_tai, "viec_agent": L.viec_agent, "git": L.git_tinh_trang, "nhac": L.nhac}[name]
        return _gioi_han(fn, 40)
    return _f


# ---------------------------------------------------------------- YouTube fact blocks (read-only)
_yt_cache: dict = {}


def _yt() -> dict:
    """Channel numbers from ngoai/so-lieu-youtube.js (read-only YouTube APIs), cached 10 minutes."""
    import subprocess
    import time
    if _yt_cache.get("t", 0) > time.time() - 600:
        return _yt_cache["d"]
    try:
        r = subprocess.run([NODE, str(NGOAI / "so-lieu-youtube.js")], capture_output=True, text=True, timeout=40)
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        d = {"ok": False, "error": type(e).__name__}
    _yt_cache.update(t=time.time(), d=d)
    return d


def _app(path: str) -> dict:
    try:
        return requests.get(APP + path, timeout=30).json()
    except Exception:  # noqa: BLE001
        return {}


def _da_dang() -> list[dict]:
    try:
        return json.loads((NGOAI / "da-dang.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def f_yt_so_lieu(_tt: dict, _tap: str) -> str:
    snap = (_app("/api/analytics/channel").get("result") or {})
    ch, rec = snap.get("channel") or {}, snap.get("recent") or {}
    lines = ["Số liệu YouTube Analytics trễ 1–2 ngày; tổng lượt xem/đăng ký của kênh thì gần như tức thời."]
    if ch:
        lines.append(f"Kênh {ch.get('title')}: tổng {ch.get('views')} lượt xem, {ch.get('subscribers')} người đăng ký, "
                     f"{ch.get('videos')} video.")
    if rec.get("available"):
        lines.append(f"28 ngày {rec.get('startDate')} đến {rec.get('endDate')}: {rec.get('views')} lượt xem, "
                     f"{rec.get('watchHours')} giờ xem, đăng ký ròng {rec.get('netSubscribers')}.")
    yt = _yt()
    for d in (yt.get("days") or [])[-7:]:
        lines.append(f"Ngày {d['date']}: {d['views']} lượt xem, {d['watchHours']} giờ xem, đăng ký ròng {d['netSubscribers']}.")
    if not yt.get("ok"):
        lines.append(f"(Em chưa đọc được số liệu theo ngày: {yt.get('error')})")
    vids = yt.get("videos") or []
    last_day = max((d["date"] for d in yt.get("days") or []), default="")
    newer = [v for v in vids if last_day and v.get("publishedAt", "") > last_day]
    if newer:
        lines.append(f"LƯU Ý: Analytics mới có tới ngày {last_day}, chưa tính {len(newer)} video đăng sau ngày đó. "
                     "Lượt xem thật hiện tại của từng video: " +
                     "; ".join(f"{v['title']} ({v['publishedAt']}): {v['views']}" for v in newer) + ".")
    return "\n".join(lines)


def f_yt_video(_tt: dict, _tap: str) -> str:
    vids = sorted(_yt().get("videos") or [], key=lambda v: -v["views"])
    if not vids:
        return "Em chưa có dữ liệu theo từng video."
    out = ["Số lượt xem từng video là tổng từ lúc đăng (gần như tức thời), xếp từ cao xuống thấp:"]
    out += [f"{v['title']} (đăng {v['publishedAt']}, {v['duration']}): {v['views']} lượt xem, {v['likes']} like, "
            f"{v['comments']} bình luận" for v in vids[:10]]
    top = _yt().get("topVideo")
    if top:
        out.append(f"Video nhiều lượt xem nhất trong 28 ngày theo Analytics: {top['title']} ({top['views']} lượt xem).")
    return "\n".join(out)


def _tu_dang_thu() -> str:
    import subprocess
    try:
        r = subprocess.run([sys.executable, str(NGOAI / "tu-dang-kenh.py"), "--thu"], capture_output=True, text=True, timeout=60)
        return r.stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"(em chưa chạy được bảng tự đăng: {type(e).__name__})"


def f_yt_lich(_tt: dict, _tap: str) -> str:
    posted = [p for p in _da_dang() if p.get("url")]
    thu = _tu_dang_thu()
    plan = [ln.strip() for ln in thu.splitlines() if re.match(r"\s+\d\d/\d\d:", ln)]
    out = ["Tự đăng chạy 10:00 mỗi ngày theo nhịp: 1 video dài, rồi 2 ngày mỗi ngày 1 short."]
    out.append("Đã đăng: " + ("; ".join(f"{p['at']} {p['title']} {p['url']}" for p in posted[-5:]) if posted else "chưa có video nào do hệ thống tự đăng."))
    out.append("Lịch dự kiến: " + (" | ".join(plan) or "chưa có"))
    return "\n".join(out)


def f_yt_san_sang(_tt: dict, _tap: str) -> str:
    thu = _tu_dang_thu()
    keep = [ln.strip() for ln in thu.splitlines() if not re.match(r"\s+\d\d/\d\d:", ln) and not ln.startswith("Thư mục")]
    return "\n".join(keep)[:1800]


def f_yt_ban_quyen(_tt: dict, _tap: str) -> str:
    vids = _yt().get("videos") or []
    if not vids:
        return "Em chưa có dữ liệu trạng thái video."
    out = ["Trạng thái từng video theo YouTube Data API (claim Content ID chi tiết chỉ xem được trong YouTube Studio):"]
    for v in vids:
        bad = []
        if v.get("uploadStatus") not in ("processed", "uploaded"):
            bad.append(f"trạng thái {v.get('uploadStatus')}")
        if v.get("rejection"):
            bad.append(f"bị từ chối: {v['rejection']}")
        if v.get("regionBlocked"):
            bad.append("bị chặn ở một số quốc gia")
        out.append(f"{v['title']}: {v.get('privacy')}, " + (", ".join(bad) if bad else "bình thường, không bị gỡ hay chặn"))
    return "\n".join(out)


def f_yt_tu_van(_tt: dict, tap: str) -> str:
    """Advice topics: real channel numbers + the episode's own post text + lessons the system learned (tri_tue)."""
    out = [f_yt_video(_tt, tap)]
    if tap:
        import glob
        toks = [w for w in _plain(tap).split() if len(w) > 2]
        for f in sorted(glob.glob("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/05_DAU_RA/KENH/before-you-visit/*/DANG-BAI.txt")):
            if toks and all(t in _plain(f.replace("-", " ")) for t in toks) and ".ban-cu" not in f:
                txt = _gioi_han(lambda f=f: Path(f).read_text(encoding="utf-8")[:900], 15, "")
                out.append(f"Bài đăng soạn sẵn của tập ({Path(f).parent.name}):\n{txt}")
                break
    try:
        from studio import tri_tue
        bai_hoc = _gioi_han(lambda: tri_tue.goi_y_writer("before-you-visit"), 15, "")
        if bai_hoc:
            out.append("Bài học hệ thống đã tự rút ra:\n" + bai_hoc[:1200])
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(out)


FACTS = {"dang_dung": f_dang_dung, "hang_cho": f_hang_cho, "tap_xong": f_tap_xong, "tien_do": f_tien_do, "doi": f_doi,
         "nas": f_nas, "o_dia": f_o_dia, "canh_bao": f_canh_bao, "tap": f_tap, "de_tai": f_lenh("de_tai"),
         "viec_agent": f_lenh("viec_agent"), "git": f_lenh("git"), "nhac": f_lenh("nhac"),
         "yt_so_lieu": f_yt_so_lieu, "yt_video": f_yt_video, "yt_lich": f_yt_lich, "yt_san_sang": f_yt_san_sang,
         "yt_ban_quyen": f_yt_ban_quyen, "yt_y_tuong": f_yt_tu_van, "yt_tieu_de": f_yt_tu_van, "yt_giu_chan": f_yt_tu_van}


def thu_thap(chu_de: list[str], tap: str) -> str:
    tt = _tt()
    head = f"Số liệu đo lúc {tt.get('luc', '?')} (chế độ lưu: {tt.get('che_do', '?')})."
    blocks = []
    for c in chu_de:
        try:
            blocks.append(f"[{c}]\n" + FACTS[c](tt, tap))
        except Exception as e:  # noqa: BLE001
            blocks.append(f"[{c}]\n(em chưa đọc được: {type(e).__name__})")
    return head + "\n" + "\n".join(blocks)


# ---------------------------------------------------------------- models (free only)
def _gemini(system: str, user: str, json_out: bool, max_tokens: int, timeout: int = 20) -> str | None:
    try:
        from studio import ai_gemini
        from studio.common import load_env
        load_env()
        key = ai_gemini._key()
    except Exception:  # noqa: BLE001
        return None
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0}}
    if json_out:
        body["generationConfig"]["responseMimeType"] = "application/json"
    for model in GEMINI_MODELS:
        try:
            r = requests.post(f"{ai_gemini.API}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=(8, timeout))
            if r.status_code == 200:
                return ai_gemini._text(r.json()).strip()
        except requests.Timeout:
            return None  # Gemini is slow right now: go straight to the local model instead of waiting again
        except Exception:  # noqa: BLE001
            continue
    return None


def _local(system: str, user: str, json_out: bool, max_tokens: int, timeout: int = 35) -> str | None:
    for model in LOCAL_MODELS:
        try:
            body = {"model": model, "stream": False, "options": {"temperature": 0, "num_predict": max_tokens},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if model.startswith("qwen3"):
                body["think"] = False
            if json_out:
                body["format"] = "json"
            r = requests.post(OLLAMA, json=body, timeout=timeout).json()
            txt = re.sub(r"<think>.*?</think>", "", r["message"]["content"], flags=re.S).strip()
            if txt:
                return txt
        except requests.Timeout:
            return None  # the Mac is busy (building): answer from the facts instead
        except Exception:  # noqa: BLE001
            continue
    return None


# ---------------------------------------------------------------- 1. intent
def _intent_prompt() -> str:
    import lenh_zalo as L
    cmds = L.LLM_PROMPT.split("\n", 1)[1].split("hoi = ")[0]
    topics = "\n".join(f"{k} = {v}" for k, v in TOPICS.items())
    return ("Bạn phân tích tin nhắn của chủ kênh gửi bot Zalo điều khiển hệ thống làm video YouTube địa danh trên Mac mini "
            "(các đội máy viết kịch bản, tải cảnh, dựng video; lưu trên NAS).\n"
            "Chọn loai:\n"
            "- hoi: anh HỎI về hệ thống (kể cả hỏi tình hình, bao giờ xong, vì sao, còn bao nhiêu, có chạy không), "
            "hoặc HỎI bất kỳ điều gì về kênh YouTube (số liệu, video, lịch đăng, bản quyền, ý tưởng, tiêu đề, SEO, giữ chân "
            "người xem, vì sao view thấp, xin gợi ý). Câu xin gợi ý/tư vấn về YouTube là hoi, không phải lenh.\n"
            "- lenh: anh RA LỆNH làm một việc có trong DANH SÁCH LỆNH (dừng, chạy, dựng lại, bỏ tập, đẩy git, ...). "
            "Câu có dạng hỏi ('được không', 'chưa', 'có ... không', dấu ?) là hoi, kể cả khi nhắc tới việc chạy/dừng.\n"
            "- chua_lam_duoc: anh yêu cầu làm một việc liên quan hệ thống nhưng KHÔNG có trong danh sách lệnh "
            "(ví dụ: chuyển sang lưu trên Mac, đăng YouTube, sửa mã, xoá tệp tuỳ ý).\n"
            "- ngoai: câu không liên quan hệ thống hay YouTube (thời tiết, chuyện đời, kiến thức chung, chào hỏi).\n"
            "Với hoi, chọn 1–3 chu_de sát nhất câu hỏi từ danh sách CHỦ ĐỀ (đừng chọn thừa). "
            "Câu hỏi về một tập/địa danh cụ thể (Paris, Istanbul...) thì có 'tap' và ghi tên vào trường tap.\n"
            "Với lenh, ghi tên lệnh vào trường lenh và tên tập/đội/tâm trạng vào trường tap.\n\n"
            f"CHỦ ĐỀ:\n{topics}\n\nDANH SÁCH LỆNH:\n{cmds}\n"
            'Chỉ trả về JSON: {"loai": "...", "chu_de": ["..."], "tap": "...", "lenh": "..."}')


TU_KHOA = [  # keyword fallback when no model answers
    (("dang dung", "den dau", "bao lau", "khi nao xong", "bao gio xong", "may gio xong", "phan tram"), "dang_dung"),
    (("hang cho", "cho dung", "con bao nhieu", "con may", "tam dung", "dung tiep"), "hang_cho"),
    (("xong chua", "moi xong", "hom nay", "da xong", "video moi", "tap moi"), "tap_xong"),
    (("tien do", "muc tieu", "100", "toc do"), "tien_do"),
    (("doi", "chay khong", "co chay", "dung chua"), "doi"),
    (("nas", "dong bo", "ban tam"), "nas"),
    (("o dia", "dung luong", "o cung", " gb", "trong bao nhieu"), "o_dia"),
    (("loi", "canh bao", "su co", "hong"), "canh_bao"),
    (("view", "luot xem", "dang ky", "sub", "kenh", "tuan nay", "28 ngay"), "yt_so_lieu"),
    (("video nao", "nhieu view", "hieu qua", "like", "binh luan"), "yt_video"),
    (("mai dang", "dang gi", "lich dang", "da dang"), "yt_lich"),
    (("san sang dang", "bi chan"), "yt_san_sang"),
    (("ban quyen", "content id", "bi go", "gay"), "yt_ban_quyen"),
    (("y tuong",), "yt_y_tuong"), (("tieu de", "thumbnail", "seo", "the tag", "mo ta"), "yt_tieu_de"),
    (("giu chan", "view thap", "tang view", "it view"), "yt_giu_chan"),
    (("de tai",), "de_tai"), (("agent",), "viec_agent"), (("git", "github", "ma nguon"), "git"), (("nhac",), "nhac"),
]


def _tu_khoa(text: str) -> dict:
    t = " " + _plain(text) + " "
    chu_de = [c for keys, c in TU_KHOA if any(k in t for k in keys)]
    return {"loai": "hoi" if chu_de else "ngoai", "chu_de": list(dict.fromkeys(chu_de))[:3], "tap": "", "lenh": "",
            "nguon": "tu-khoa"}


def _parse(raw: str | None) -> dict | None:
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        d = json.loads(m.group(0) if m else raw)
    except (ValueError, AttributeError):
        return None
    loai = str(d.get("loai", "")).strip()
    if loai not in ("hoi", "lenh", "chua_lam_duoc", "ngoai"):
        return None
    cd = d.get("chu_de") or []
    cd = [c for c in (cd if isinstance(cd, list) else [cd]) if c in TOPICS][:3]
    return {"loai": loai, "chu_de": cd, "tap": str(d.get("tap") or "")[:60], "lenh": str(d.get("lenh") or "").strip()}


def phan_loai(text: str) -> dict:
    sysmsg, user = _intent_prompt(), "Tin nhắn: " + text[:500]
    for name, fn in (("gemini", _gemini), ("cuc-bo", _local)):
        d = _parse(fn(sysmsg, user, True, 120))
        if d:
            if d["loai"] == "hoi" and not d["chu_de"]:
                d["chu_de"] = _tu_khoa(text)["chu_de"] or ["doi", "dang_dung"]
            if "dang_dung" in d["chu_de"] and "hang_cho" not in d["chu_de"]:  # 'when done?' also needs the queue
                d["chu_de"].append("hang_cho")
            if d["tap"] and "tap" not in d["chu_de"] and d["loai"] == "hoi":
                d["chu_de"] = (d["chu_de"] + ["tap"])[:4]
            d["nguon"] = name
            return d
    return _tu_khoa(text)


# ---------------------------------------------------------------- 2. answer
TRA_LOI_SYS = ("Bạn là bot Zalo của hệ thống làm video YouTube trên Mac mini của chủ kênh. Xưng 'em', gọi 'anh', tiếng Việt.\n"
               "Luật bắt buộc:\n"
               "1. Câu đầu tiên trả lời THẲNG đúng điều anh hỏi, nêu rõ tên tập/đội đang nói tới. Không chào, không nhắc lại "
               "câu hỏi, không kể thứ anh không hỏi.\n"
               "2a. Hỏi 'ổn không', 'có chạy không' thì trả lời theo tình trạng HIỆN TẠI; cảnh báo cũ chỉ nhắc thêm, ghi rõ là "
               "đã xảy ra lúc mấy giờ.\n"
               "2b. Cảnh báo, lỗi luôn ghi kèm giờ xảy ra như trong dữ liệu (để anh biết cái nào cũ, cái nào mới).\n"
               "2. Mọi con số, tên tập, giờ giấc chỉ được lấy từ DỮ LIỆU bên dưới, chép đúng như dữ liệu. Không tự tính số mới.\n"
               "3. Điều suy ra (không ghi thẳng trong dữ liệu) phải mở đầu bằng 'Em đoán:'. Dự kiến/ước tính trong dữ liệu thì "
               "ghi rõ là ước tính.\n"
               "4. Dữ liệu không trả lời thẳng được thì nói điều dữ liệu cho thấy sát nhất (ví dụ 'Hiện không có tập nào đang "
               "dựng, đội dựng đang tạm dừng'); hoàn toàn không có thì nói 'Em chưa có số liệu về ...'. Không đoán.\n"
               "5. Tối đa 4 câu ngắn, không dùng markdown, không dùng dấu *.\n"
               "6. Không thêm câu thừa, lời khuyên chung hay câu rào đón. Không nói là em đã làm hay sẽ làm gì.\n"
               "7. Chỉ gợi ý lệnh Zalo khi anh hỏi có làm được/nên làm gì, hoặc khi dữ liệu cho thấy chính thứ anh hỏi đang bị "
               "dừng (ví dụ 'Đội dựng đang tạm dừng (cờ dừng), anh nhắn: chạy đội dựng').")


YT_SYS = ("Bạn là bot Zalo trả lời chủ kênh về kênh YouTube của anh. Xưng 'em', gọi 'anh', tiếng Việt.\n"
          "Luật bắt buộc:\n"
          "1. Câu đầu tiên trả lời THẲNG đúng điều anh hỏi. Không chào, không nhắc lại câu hỏi.\n"
          "2. Mọi con số, tên video, ngày giờ chỉ lấy từ DỮ LIỆU, chép đúng. Không tự tính số mới. Thiếu dữ liệu thì nói "
          "'Em chưa có dữ liệu về ...'. Khi nói số liệu Analytics, nhắc nó trễ 1–2 ngày.\n"
          "3. Câu hỏi 'vì sao', 'nên làm gì', xin gợi ý: phân tích từ dữ liệu (so sánh video với nhau, short với video dài) "
          "rồi đưa 2–3 việc cụ thể. Điều suy ra mở đầu bằng 'Em đoán:'.\n"
          "4. Gợi ý tiêu đề: tiếng Anh (kênh cho người xem nói tiếng Anh), dưới 70 ký tự, đánh số 1. 2. 3.\n"
          "5. Tối đa 8 dòng, không markdown, không dấu *. Không chúc, không câu xã giao, không nói em làm được hay không làm "
          "được gì.\n"
          "6. Nếu DỮ LIỆU ghi 'LƯU Ý' thì dùng lưu ý đó để giải thích số liệu (ví dụ Analytics chưa tính tới video mới).")


def _so(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", s))


def _hop_le(reply: str, facts: str, question: str) -> bool:
    """Reject answers with numbers that are neither in the facts nor in anh's question (invented numbers)."""
    if not reply or len(reply) > 900:
        return False
    allowed = _so(facts) | _so(question) | {"0", "1", "2", "3", "4", "12", "20", "100"}
    allowed |= {a.replace(".", ",") for a in allowed} | {a.replace(",", ".") for a in allowed}
    return _so(reply) <= allowed


def tra_loi_hoi(text: str, d: dict) -> tuple[str, str]:
    facts = thu_thap(d["chu_de"], d.get("tap", ""))
    user = f"DỮ LIỆU:\n{facts}\n\nCÂU HỎI CỦA ANH: {text[:800]}"
    yt = bool(set(d["chu_de"]) & YT_TOPICS)
    advice = bool(set(d["chu_de"]) & YT_ADVICE)
    sysmsg = YT_SYS if yt else TRA_LOI_SYS
    for name, fn in (("gemini", _gemini), ("cuc-bo", _local)):
        kw = {"timeout": 60} if fn is _local and yt else {}  # 8 lines on qwen3:8b need longer than the 35 s default
        reply = fn(sysmsg, user, False, 500 if yt else 400, **kw)
        reply = (reply or "").replace("*", "").strip()
        if yt:
            reply = "\n".join(reply.splitlines()[:8])
        # titles may carry list numbers (1. 2. 3., "9 Things"): allow small numbers on advice answers only
        extra = " ".join(str(i) for i in range(1, 21)) if advice else ""
        if _hop_le(reply, facts + " " + extra, text):
            return reply, name
    # no model (or the model invented numbers): the facts for the asked topics are the answer
    body = "\n".join(ln for ln in facts.splitlines()[1:] if not (ln.startswith("[") and ln.endswith("]")))
    return "Số liệu thật về điều anh hỏi:\n" + body[:1500], "so-lieu"


def tra_loi(text: str) -> dict:
    """Main entry. Returns {"loai", "tra_loi" (when answered), "lenh", "tap", "nguon"}."""
    d = phan_loai(text)
    if d["loai"] == "ngoai":
        d["tra_loi"] = KHONG_BIET
    elif d["loai"] == "chua_lam_duoc":
        d["tra_loi"] = CHUA_LAM_DUOC
    elif d["loai"] == "hoi":
        d["tra_loi"], d["nguon_tra_loi"] = tra_loi_hoi(text, d)
    return d


if __name__ == "__main__":  # python tools/hieu_cau_hoi.py "câu hỏi"  (read-only, prints intent + answer)
    q = " ".join(sys.argv[1:]) or "tập đang dựng bao giờ xong?"
    print(json.dumps(tra_loi(q), ensure_ascii=False, indent=1))
