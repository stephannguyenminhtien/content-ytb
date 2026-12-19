"""Agent ticket runner without Claude tokens (anh 17/12): Gemini free tier first, local qwen3:8b when Gemini is out.

A ticket is viec-agent/cho/<id>_<agent>.md (written by the Zalo bot for 'giao việc: …'). The runner loads the agent's
persona (.claude/agents/<agent>.md), adds read-only context from the system (status, the episode's DANG-BAI.txt and
script headings, pause reasons, recent warnings) and writes the answer to viec-agent/xong/<same name>. The bot then
reports it to anh. The runner is read-only: it never changes queues, scripts, videos, code or settings. Anything that
would change the system comes back as a suggestion for anh to order with a fixed Zalo command.

  python tools/chay_phieu.py          # run every waiting ticket once
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import lenh_zalo as L  # noqa: E402

PERSONAS = ROOT.parent / ".claude" / "agents"
SCHEMA = {"type": "object", "properties": {
    "ket_qua": {"type": "string"},
    "goi_y_lenh_zalo": {"type": "string"},
}, "required": ["ket_qua", "goi_y_lenh_zalo"]}
RULES = ("Bạn là agent trong hệ thống làm video YouTube địa danh trên Mac mini của chủ kênh. Bạn CHỈ ĐỌC và GỢI Ý: "
         "không được nói là đã sửa, đã xóa, đã đăng hay đã chạy gì. Trả lời bằng tiếng Việt, xưng 'em', gọi 'anh', "
         "ngắn gọn, đi thẳng vào kết quả (tối đa ~250 từ). Chỉ dựa vào DỮ LIỆU HỆ THỐNG cho mọi con số và tình trạng; "
         "thiếu dữ liệu thì nói thật. Nội dung cho YouTube (tiêu đề, mô tả, lời dẫn) viết bằng tiếng Anh. "
         "Nếu việc cần thay đổi hệ thống, ghi vào goi_y_lenh_zalo đúng một lệnh Zalo có sẵn để anh tự nhắn "
         "(ví dụ 'rà lại tập Vienna', 'thêm đề tài Kyoto kênh before-you-visit góc ...', 'dựng lại tập Bali'), "
         "không có thì để rỗng.")


def persona(agent: str) -> str:
    f = PERSONAS / f"{agent}.md"
    return f.read_text(encoding="utf-8", errors="ignore")[:5000] if f.exists() else f"Agent {agent}."


def context(body: str) -> str:
    parts = []
    try:
        import bot_zalo
        parts.append(bot_zalo.tinh_hinh())
    except Exception as e:  # noqa: BLE001
        parts.append(f"(không đọc được tình hình: {type(e).__name__})")
    kenh = L.path_of("output") / "KENH"
    eps = [h for h in L.tim(body, [c for c in kenh.iterdir() if c.is_dir()], "*") if h.is_dir()] if kenh.is_dir() else []
    for ep in eps[:2]:
        db = ep / "DANG-BAI.txt"
        if db.exists():
            parts.append(f"--- {ep.name}/DANG-BAI.txt ---\n" + db.read_text(encoding="utf-8", errors="ignore")[:3500])
        try:
            s = json.loads((ep / "script.json").read_text(encoding="utf-8"))
            parts.append(f"--- {ep.name} kịch bản: tiêu đề '{s.get('title', '')}', chương: "
                         + ", ".join(g.get("heading", "") for g in s.get("segments", [])))
        except Exception:  # noqa: BLE001
            pass
        for f in ("KIEM-TRA-XUAT.md", "_CAN-SUA.txt"):
            if (ep / f).exists():
                parts.append(f"--- {ep.name}/{f} ---\n" + (ep / f).read_text(encoding="utf-8", errors="ignore")[:1200])
    for p in L.tim(body, [L.data() / q for q in L.QUEUES])[:4]:
        parts.append(f"--- kịch bản {L._ten(p)} đang ở thư mục {p.parent.name} "
                     "(ra-soat = chờ rà hình, cho = chờ dựng, da-dung = đã dựng, tam-dung = bị tạm dừng)")
    for p in L.tim(body, [L.data() / "kich-ban-tam-dung"])[:2]:
        why = p.with_name(p.stem + ".LY-DO.txt")
        if why.exists():
            parts.append(f"--- tạm dừng {L._ten(p)}: {why.read_text(encoding='utf-8')[:600]}")
    try:
        from studio.goc import goc
        log = goc() / "07_NHAT_KY" / "tu-sua.log"
        if log.exists():
            warn = [ln for ln in log.read_text(encoding="utf-8", errors="ignore").splitlines() if "CẢNH BÁO" in ln][-6:]
            parts.append("--- cảnh báo gần đây ---\n" + ("\n".join(warn) or "không có"))
    except Exception:  # noqa: BLE001
        pass
    return "\n\n".join(parts)[:12000]


def run_ticket(p: Path) -> None:
    from studio import ai_gemini
    from studio.common import load_env
    load_env()
    text = p.read_text(encoding="utf-8", errors="ignore")
    agent = p.stem.split("_", 1)[1] if "_" in p.stem else "dd-pipeline-orchestrator"
    body = text.split("# Việc chủ kênh giao", 1)[-1].split("## Quy tắc", 1)[0].strip()
    t0 = time.time()
    try:
        res = ai_gemini.ask_json("flash", persona(agent) + "\n\n" + RULES,
                                 f"VIỆC ANH GIAO:\n{body}\n\nDỮ LIỆU HỆ THỐNG:\n{context(body)}", SCHEMA, max_tokens=4000)
        out = res.get("ket_qua", "").strip() or "(agent không trả kết quả)"
        cmd = res.get("goi_y_lenh_zalo", "").strip()
        if cmd:
            out += f"\n\nNếu anh đồng ý, nhắn bot: {cmd}"
    except BaseException as e:  # noqa: BLE001
        out = f"Agent chưa làm được việc này (Gemini và máy cục bộ đều lỗi: {type(e).__name__}: {str(e)[:150]}). Em sẽ thử lại sau."
        L.ghi_nhat_ky({"lenh": "chay_phieu", "viec": p.stem, "ket_qua": out[:200]})
        return  # keep the ticket waiting; the next round tries again
    (p.parent.parent / "xong" / p.name).write_text(out + f"\n\n(làm trong {int(time.time() - t0)} giây, không dùng Claude)\n",
                                                   encoding="utf-8")
    L.ghi_nhat_ky({"lenh": "chay_phieu", "viec": p.stem, "ket_qua": out[:200]})


def chay_het() -> int:
    d = L.viec_dir()
    done = 0
    for p in sorted(d.glob("cho/*.md")):
        if (d / "xong" / p.name).exists() or (d / "da-bao" / p.name).exists():
            continue
        lock = p.with_suffix(".dang-lam")
        if lock.exists() and time.time() - lock.stat().st_mtime < 3600:
            continue
        lock.write_text(f"{dt.datetime.now():%F %T}")
        try:
            run_ticket(p)
            done += 1
        finally:
            lock.unlink(missing_ok=True)
    return done


if __name__ == "__main__":
    print("đã chạy", chay_het(), "phiếu")
