"""Kịch bản sau phải hay hơn kịch bản trước (chủ kênh 19/12).

1. nguyen_tac(): nguyên tắc viết của anh (NAS 00_TRI_NAO/Tu-duy/NGUYEN-TAC-KICH-BAN.md) đưa vào lời nhắn đội viết.
2. cach_lam_cu(): mở đầu + tiêu đề các tập trước CÙNG KÊNH, để tập mới không lặp công thức (mỗi video một cách riêng).
3. diem_can(): điểm tối thiểu = max(9, trung vị 3 tập gần nhất cùng kênh) — tập mới không được thấp hơn tập trước.
4. ghi_diem(): lưu điểm từng vòng lên NAS 00_TRI_NAO/Tu-duy/diem-kich-ban.jsonl (bộ nhớ để học).
Không bao giờ làm hỏng đội viết: NAS treo/lỗi đọc → trả rỗng / giá trị mặc định.
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
from pathlib import Path

from .common import path_of
from . import tri_tue

DIEM_SAN = 9


def _thu_muc_kich_ban() -> list[Path]:
    d = path_of("data")
    return [d / "kich-ban-da-dung", d / "kich-ban-cho"]


def _cung_kenh(kenh: str, n: int = 5) -> list[dict]:
    out = []
    for q in _thu_muc_kich_ban():
        try:
            files = sorted(q.glob("*.json"), reverse=True)
        except OSError:
            continue
        for f in files:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            o = (d.get("meta") or {}).get("out", "")  # KENH/<kênh>/<ngày>_<tập>
            if kenh and o.split("/")[1:2] == [kenh]:
                out.append(d)
    out.sort(key=lambda d: (d.get("meta") or {}).get("out", ""), reverse=True)
    return out[:n]


def nguyen_tac() -> str:
    txt = tri_tue._doc_co_han(tri_tue.thu_muc() / "NGUYEN-TAC-KICH-BAN.md", tri_tue.GIOI_HAN_GIAY) or ""
    txt = txt.strip()
    out = f"\n\nTHE OWNER'S SCRIPT PRINCIPLES (follow all of them):\n{txt[:2500]}\n" if txt else ""
    # bài học tuần từ số liệu giữ chân thật + kênh top (lịch tự học tối Chủ nhật ghi lên NAS)
    hoc = (tri_tue._doc_co_han(tri_tue.thu_muc() / "BAI-HOC-SO-LIEU.md", tri_tue.GIOI_HAN_GIAY) or "").strip()
    if hoc:
        out += f"\nLESSONS FROM OUR REAL VIEWER DATA AND TOP TRAVEL CHANNELS (apply them):\n{hoc[:1500]}\n"
    return out


def cach_lam_cu(kenh: str, n: int = 5) -> str:
    rows = []
    for d in _cung_kenh(kenh, n):
        beats = [b for g in d.get("segments", []) for b in g.get("beats", [])]
        first = ((beats[0].get("en") or beats[0].get("text") or "") if beats else "")[:160]
        rows.append(f"- \"{(d.get('title_en') or d.get('title') or '')[:90]}\" — opened with: \"{first}\"")
    if not rows:
        return ""
    return ("\n\nPREVIOUS VIDEOS ON THIS CHANNEL (do NOT reuse their opening style, structure or ending; this video "
            "needs its own way in: a different hook type, a different chapter rhythm, a different payoff):\n"
            + "\n".join(rows) + "\n")


def diem_can(kenh: str) -> int:
    diem = []
    for d in _cung_kenh(kenh, 3):
        v = ((d.get("meta") or {}).get("cham_diem") or {}).get("diem")
        if isinstance(v, (int, float)):
            diem.append(v)
    return max(DIEM_SAN, int(statistics.median(diem))) if diem else DIEM_SAN


def ghi_diem(tid: str, kenh: str, vong: int, sc: dict, can: int) -> None:
    try:
        f = tri_tue.thu_muc() / "diem-kich-ban.jsonl"
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"luc": dt.datetime.now().isoformat(timespec="seconds"), "tap": tid, "kenh": kenh,
                                 "vong": vong, "diem": sc.get("diem"), "can": can,
                                 "truot": [n for n, v in (sc.get("muc") or {}).items() if not v.get("dat")]},
                                ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass
