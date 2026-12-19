"""Zalo bot service: anh controls the pipeline from his phone. Runs without Claude (service role "bot").

Only messages from anh's own chat (ZALO_CHAT_ID in .env) are obeyed; anything else is ignored.
Commands (Vietnamese, accents optional):
  tình hình   → finished today, ready-to-send count, what is building, queue sizes
  mới nhất    → last finished episode with its phone link
  dừng        → pause every team safely (creates data/DUNG.flag)
  chạy        → resume (removes data/DUNG.flag)
  giúp        → this list
"""
import datetime as dt
import json
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio.bao_zalo import API, _env  # noqa: E402
from studio.common import path_of  # noqa: E402

from studio.goc import goc as _goc  # noqa: E402
NAS = _goc()
HELP = "Nhắn 'giúp' để xem các lệnh em làm được."


def plain(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d").strip()


def report_rows() -> list[list[str]]:
    f = NAS / "05_DAU_RA" / "BAO-CAO.md"
    rows = []
    for ln in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) >= 7 and cells[0][:4].isdigit():
            rows.append(cells)
    return rows


def tinh_hinh() -> str:
    data = path_of("data")
    rows = report_rows()
    today = dt.date.today().isoformat()
    done_today = [r for r in rows if r[0].startswith(today)]
    ok = [r for r in rows if "GỬI ĐƯỢC" in r[5]]
    q_build = [p.stem for p in (data / "kich-ban-cho").glob("*.json")]
    q_review = [p.stem for p in (data / "kich-ban-ra-soat").glob("*.json")]
    building = [p.stem for p in (data / "kich-ban-cho").glob("*.dang-dung")]
    q_build = [x for x in q_build if x not in building]  # anh 17/12: the episode being built is not also "waiting"
    paused = (data / "DUNG.flag").exists()
    return (f"📊 Kênh YTB lúc {dt.datetime.now():%H:%M}{' · ĐANG TẠM DỪNG' if paused else ''}\n"
            f"Xong hôm nay ({today}): {len(done_today)} tập: {', '.join(r[1] + ' (' + r[5].replace('*', '') + ')' for r in done_today) or 'chưa có'}\n"
            f"Tổng tập gửi được từ trước tới nay: {len(ok)}: {', '.join(r[1] for r in ok)}\n"
            f"Đang dựng: {', '.join(building) or 'không'}\n"
            f"Chờ dựng ({len(q_build)}): {', '.join(q_build) or 'không'}\n"
            f"Chờ rà hình ({len(q_review)}): {', '.join(q_review) or 'không'}")


def moi_nhat() -> str:
    rows = report_rows()
    if not rows:
        return "Chưa có tập nào xong."
    r = rows[-1]
    folder = Path(r[6])
    kenh = path_of("output") / "KENH"
    rel = folder.relative_to(kenh).as_posix() if folder.is_relative_to(kenh) else folder.name
    return (f"🎬 {r[1]} · {r[2]} · {r[5].replace('*', '')} · xong lúc {r[0][11:]}\n"
            f"Xem (bật Tailscale): http://your-mac.your-tailnet.ts.net:8781/{quote(rel)}/xem-tren-dien-thoai/")


def handle(text: str) -> str:
    """Fixed command table first (tools/lenh_zalo.py); anything that is not a command goes to the Q&A model."""
    sys.path.insert(0, str(ROOT / "tools"))
    import lenh_zalo
    reply = lenh_zalo.xu_ly(text, tinh_hinh, moi_nhat)
    return reply if reply is not None else hoi_dap(text)


def context() -> str:
    """Real system data the model answers from (no secrets, no file contents beyond status)."""
    rows = report_rows()[-12:]
    alerts = []
    f = NAS / "07_NHAT_KY" / "tu-sua.log"
    if f.exists():
        alerts = [ln for ln in f.read_text(encoding="utf-8", errors="ignore").splitlines() if "CẢNH BÁO" in ln][-8:]
    data = path_of("data")
    topics = json.loads((data / "de-tai.json").read_text(encoding="utf-8"))
    waiting = [t["place"] for t in topics if t.get("trang_thai") == "cho"]
    return "\n".join([tinh_hinh(), "", "Các tập gần đây (lúc | tập | dài | âm thanh | khớp hình | kết luận):"] +
                     [" | ".join(r[:6]) for r in rows] + ["", "Cảnh báo gần đây:"] + (alerts or ["không có"]) +
                     ["", f"Đề tài chờ viết: {', '.join(waiting[:30]) or 'không'}",
                      "Mỗi tập mất khoảng 45–65 phút để dựng; 1 máy dựng, 1 đội viết; video thật, ≥ 8 phút, kèm 2 Shorts."])


SYS = ("Bạn là trợ lý của dây chuyền làm video YouTube trên máy Mac mini của chủ kênh. Trả lời bằng tiếng Việt, "
       "ngắn gọn (tối đa 6 câu), xưng 'em', gọi 'anh'. Chỉ dựa vào DỮ LIỆU HỆ THỐNG bên dưới cho mọi câu về tình hình, "
       "số tập, lỗi, giờ dự kiến; nếu dữ liệu không có thì nói thật là chưa có. Câu hỏi chung thì trả lời theo hiểu biết "
       "của bạn. Bạn KHÔNG tự chạy lệnh; nếu anh muốn làm việc gì, nhắc anh nhắn 'giúp' để xem danh sách lệnh."
       " Việc khác cần sửa hệ thống thì bảo anh nhắn trong dự án Claude.")


def hoi_dap(text: str) -> str:
    try:
        from studio import ai_gemini
        from studio.common import load_env
        load_env()
        body = {"systemInstruction": {"parts": [{"text": SYS + "\n\nDỮ LIỆU HỆ THỐNG:\n" + context()}]},
                "contents": [{"role": "user", "parts": [{"text": text[:1500]}]}],
                "generationConfig": {"maxOutputTokens": 800, "temperature": 0.3}}
        resp = None
        for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest"):  # free lite first: fast
            try:
                resp = ai_gemini._post(model, body, tries=1)
                break
            except Exception:  # noqa: BLE001
                continue
        if resp is None:
            raise RuntimeError("Gemini hết lượt")
        return ai_gemini._text(resp).strip() or HELP
    except BaseException as e:  # noqa: BLE001  (quota / no key): fall back to the plain status
        return f"Em chưa trả lời được câu này (Gemini: {type(e).__name__}). {tinh_hinh()}\n{HELP}"



def handle_safe(text: str) -> str:
    """Always answer within ~90 s, even when the NAS hangs (status data lives on the NAS)."""
    import subprocess
    import threading
    try:
        nas = subprocess.run(["/bin/test", "-d", str(path_of("data") / "kich-ban-cho")], timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        nas = False
    if not nas:
        t = plain(text)
        if any(k in t for k in ("dung", "stop")):
            return "NAS đang mất kết nối nên chưa ghi được lệnh dừng; các đội đang tự tạm nghỉ vì không có NAS."
        return ("⚠️ NAS NAS_DATA đang mất kết nối với Mac mini, các đội tạm nghỉ và máy đang tự gắn lại. "
                "Nếu quá 10 phút chưa ổn, anh mở Finder trên Mac mini, bấm NAS_DATA ở mục Mạng.")
    out = {}
    th = threading.Thread(target=lambda: out.setdefault("r", handle(text)), daemon=True)
    th.start()
    th.join(150)  # intent + answer: Gemini ≤ 2×20 s, local model ≤ 2×35 s, NAS reads ≤ 40 s
    return out.get("r") or "Em đang xử lý chậm (Gemini hoặc NAS chậm). " + HELP


_runner = None


def main():
    token, me = _env("ZALO_BOT_TOKEN"), _env("ZALO_CHAT_ID")
    if not token or not me:
        print("chưa có ZALO_BOT_TOKEN / ZALO_CHAT_ID", flush=True)
        time.sleep(600)
        return
    while True:
        try:
            d = requests.post(API.format(token=token, method="getUpdates"), json={"timeout": 30}, timeout=60).json()
        except Exception:  # noqa: BLE001
            time.sleep(10)
            continue
        global _runner
        if _runner is None or not _runner.is_alive():  # agent tickets run here: Gemini free → local qwen3, never Claude
            import threading
            def _tickets():
                try:
                    import chay_phieu
                    chay_phieu.chay_het()
                except Exception as e:  # noqa: BLE001
                    print("chạy phiếu lỗi:", type(e).__name__, str(e)[:120], flush=True)
            sys.path.insert(0, str(ROOT / "tools"))
            _runner = threading.Thread(target=_tickets, daemon=True)
            _runner.start()
        try:  # agents' finished tickets → report to anh (the bot is the only place that reports)
            sys.path.insert(0, str(ROOT / "tools"))
            import lenh_zalo
            for note in lenh_zalo.bao_viec_xong():
                requests.post(API.format(token=token, method="sendMessage"), json={"chat_id": me, "text": note[:1900]}, timeout=30)
        except Exception as e:  # noqa: BLE001
            print("báo việc agent lỗi:", type(e).__name__, flush=True)
        if not d.get("ok"):
            continue  # 408 = no new message within the long-poll window
        res = d.get("result")
        for u in res if isinstance(res, list) else [res]:
            m = (u or {}).get("message") or {}
            cid = str((m.get("chat") or {}).get("id") or "")
            if cid != me or not m.get("text"):
                continue  # only anh's own chat is obeyed
            print(f"{time.strftime('%H:%M:%S')} nhận: {m['text'][:60]}", flush=True)
            reply = handle_safe(m["text"])
            r = requests.post(API.format(token=token, method="sendMessage"), json={"chat_id": me, "text": reply[:1900]},
                              timeout=30)
            print(f"{time.strftime('%H:%M:%S')} trả lời {len(reply)} ký tự · {'ok' if r.ok else r.status_code}", flush=True)


if __name__ == "__main__":
    main()
