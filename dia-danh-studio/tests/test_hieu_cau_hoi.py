"""Offline checks for the Zalo bot's free-form questions (tools/hieu_cau_hoi.py). No network, no NAS, no models.

1. questions are told apart from fixed commands ('tình hình' stays a command, 'Istanbul khi nào xong' is a question)
2. the number guard rejects an answer with a number that is not in the facts
3. a change the intent model reads from a sentence waits for 'đồng ý' (nothing runs), even phrased as a question
4. an unrelated question gets 'không biết'; 'chạy đội viết' waits for 'đồng ý'
Run:  python -m tests.test_hieu_cau_hoi
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import hieu_cau_hoi as H  # noqa: E402
import lenh_zalo as L  # noqa: E402


def _isolate():
    L.PENDING = Path(tempfile.mkdtemp(prefix="zalo_test_")) / "pending.json"
    L.ghi_nhat_ky = lambda e: None
    ran = []
    for name in ("dung", "chay", "dung_doi", "chay_doi", "bo_tap", "dung_lai", "don_o", "day_git", "dong_bo_nas"):
        setattr(L, name, lambda *a, _n=name, **k: ran.append(_n) or f"ran {_n}")
    return ran


def test_question_detection() -> None:
    assert L.la_cau_hoi("Istanbul khi nào xong")
    assert L.la_cau_hoi("Có dựng tiếp được không")
    assert L.la_cau_hoi("ổ mac còn bao nhiêu?")
    assert not L.la_cau_hoi("tình hình")
    assert not L.la_cau_hoi("dừng đội viết")


def test_number_guard() -> None:
    facts = "Đang dựng st-paris: 45%, dự kiến xong 19:59 (còn khoảng 9 phút)."
    assert H._hop_le("Tập st-paris xong lúc 19:59, còn khoảng 9 phút.", facts, "bao giờ xong")
    assert not H._hop_le("Tập st-paris xong lúc 20:30.", facts, "bao giờ xong")


def test_model_action_needs_confirm() -> None:
    ran = _isolate()
    old = H.tra_loi
    try:
        H.tra_loi = lambda text: {"loai": "lenh", "lenh": "chay", "tap": "", "chu_de": [], "nguon": "gia"}
        r = L.xu_ly("Tự xử lý rồi làm tiếp", lambda: "", lambda: "")
        assert r.startswith("⚠️") and "đồng ý" in r and not ran, r
        H.tra_loi = lambda text: {"loai": "lenh", "lenh": "bo_tap", "tap": "paris", "chu_de": [], "nguon": "gia"}
        r = L.xu_ly("bỏ tập paris được không?", lambda: "", lambda: "")
        assert r.startswith("⚠️") and not ran, r
    finally:
        H.tra_loi = old


def test_unrelated_and_writer() -> None:
    ran = _isolate()
    old = H.tra_loi
    try:
        H.tra_loi = lambda text: {"loai": "ngoai", "tra_loi": H.KHONG_BIET, "chu_de": [], "nguon": "gia"}
        assert L.xu_ly("giá vàng hôm nay bao nhiêu", lambda: "", lambda: "") == H.KHONG_BIET
        r = L.xu_ly("chạy đội viết", lambda: "", lambda: "")
        assert r.startswith("⚠️") and not ran, r
        assert L.xu_ly("tình hình", lambda: "status", lambda: "") .endswith("status")
    finally:
        H.tra_loi = old


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
