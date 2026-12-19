"""Offline checks for the build queue (no keys, no network, no NAS, never touches the live data).

1. studio.hang_cho: a script already built (video in its output folder, or a same-slug script in kich-ban-da-dung
   with a video) is parked in kich-ban-tam-dung with a reason; a new script and a planned rebuild ('dựng lại'
   renamed the old output to .ban-cu) stay in the queue.
2. tools/xoay_vong.py: with no licensed music it holds the queue and logs it (17/12 crash:
   "TypeError: 'PosixPath' object is not callable" at the music check), and it parks a duplicate before claiming it.
Run:  python -m tests.test_hang_cho
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from studio import hang_cho  # noqa: E402


def _script(p: Path, slug: str, out: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"meta": {"slug": slug, "out": out, "channel": "worth-it", "landmark": "X",
                                      "fallback": "x"}, "segments": []}), encoding="utf-8")
    return p


def _video(output: Path, out: str) -> None:
    (output / out).mkdir(parents=True, exist_ok=True)
    (output / out / "video.mp4").write_bytes(b"x")


def _tree() -> tuple[Path, Path, Path]:
    tmp = Path(tempfile.mkdtemp(prefix="hang_cho_test_"))
    data, output = tmp / "data", tmp / "output"
    for d in ("kich-ban-cho", "kich-ban-da-dung", "kich-ban-tam-dung", "kich-ban-ra-soat"):
        (data / d).mkdir(parents=True)
    output.mkdir()
    return tmp, data, output


def test_guard() -> None:
    tmp, data, output = _tree()
    try:
        q = data / "kich-ban-cho"
        new = _script(q / "1_wi-rome.json", "wi-rome", "KENH/worth-it/2026-12-17_wi-rome")
        assert hang_cho.da_dung(new, data, output) == "", "a new script must stay in the queue"

        # rule 1: its own output folder already has the video
        _video(output, "KENH/worth-it/2026-12-17_wi-istanbul")
        dup1 = _script(q / "2_wi-istanbul.json", "wi-istanbul", "KENH/worth-it/2026-12-17_wi-istanbul")
        (q / "2_wi-istanbul.tai-xong").write_text("{}")
        assert "đã có video" in hang_cho.gac_trung(dup1, data, output)
        park = data / "kich-ban-tam-dung"
        assert not dup1.exists() and (park / "2_wi-istanbul.json").exists() and (park / "2_wi-istanbul.tai-xong").exists()
        assert "dựng lại tập" in (park / "2_wi-istanbul.LY-DO.txt").read_text(encoding="utf-8")

        # rule 2: same slug already built under another file name and another date folder
        _script(data / "kich-ban-da-dung" / "0_byv-paris.json", "byv-paris", "KENH/byv/2026-12-16_byv-paris")
        _video(output, "KENH/byv/2026-12-16_byv-paris")
        dup2 = _script(q / "3_byv-paris.json", "byv-paris", "KENH/byv/2026-12-17_byv-paris")
        assert "đã dựng" in hang_cho.gac_trung(dup2, data, output)

        # a failed build in kich-ban-da-dung (no video) does not block the slug
        _script(data / "kich-ban-da-dung" / "0_wi-oslo.json", "wi-oslo", "KENH/worth-it/2026-12-16_wi-oslo")
        assert hang_cho.da_dung(_script(q / "4_wi-oslo.json", "wi-oslo", "KENH/worth-it/x"), data, output) == ""

        # planned rebuild: 'dựng lại tập X' renamed the old output to .ban-cu and moved the script back to the queue
        (output / "KENH/byv/2026-12-16_byv-paris").rename(output / "KENH/byv/2026-12-16_byv-paris.ban-cu")
        old = data / "kich-ban-da-dung" / "0_byv-paris.json"
        shutil.move(str(old), q / old.name)
        assert hang_cho.da_dung(q / old.name, data, output) == "", "a planned rebuild must not be blocked"
        assert hang_cho.da_dung(new, data, output) == "" and new.exists()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK hàng chờ: tập đã dựng bị gác ra tạm dừng (có lý do), tập mới và 'dựng lại' có chủ đích vẫn đi tiếp")


class _Stop(Exception):
    pass


def test_xoay_vong_music_hold_and_dup() -> None:
    import xoay_vong as xv
    from studio import bao_zalo, kiem_nhac
    tmp, data, output = _tree()
    nas = tmp / "nas"
    (nas / "07_NHAT_KY").mkdir(parents=True)
    saved = (xv.path_of, hang_cho.path_of, xv.NAS, kiem_nhac.safe_tracks, kiem_nhac.report, bao_zalo.gui, xv.time.sleep,
             sys.argv)
    paths = {"data": data, "output": output, "music": tmp / "music"}
    sent = []

    def fake_sleep(_s):
        raise _Stop

    try:
        xv.path_of = hang_cho.path_of = lambda k: paths[k]
        xv.NAS = nas
        bao_zalo.gui = lambda msg, *a, **k: sent.append(msg)
        xv.time.sleep = fake_sleep
        sys.argv = ["xoay_vong.py"]
        _script(data / "kich-ban-cho" / "1_wi-rome.json", "wi-rome", "KENH/worth-it/2026-12-17_wi-rome")

        # no licensed music: hold the queue, log it, tell anh; must not crash
        kiem_nhac.safe_tracks = lambda base: []
        kiem_nhac.report = lambda base: (0, ["a.mp3", "b.mp3"])
        vars(xv).pop("_nhac_bao", None)
        try:
            xv.main()
        except _Stop:
            pass
        log = (nas / "07_NHAT_KY" / "xoay-vong.log").read_text(encoding="utf-8")
        assert "GIỮ hàng dựng" in log and "2 bài bị chặn" in log, log
        assert sent and "giữ hàng" in sent[0]
        assert (data / "kich-ban-cho" / "1_wi-rome.json").exists(), "the held script must stay in the queue"

        # music ok + only a duplicate in the queue: parked and logged, never claimed or built
        (data / "kich-ban-cho" / "1_wi-rome.json").unlink()
        _video(output, "KENH/worth-it/2026-12-17_wi-istanbul")
        _script(data / "kich-ban-cho" / "2_wi-istanbul.json", "wi-istanbul", "KENH/worth-it/2026-12-17_wi-istanbul")
        kiem_nhac.safe_tracks = lambda base: [Path("ok.mp3")]
        try:
            xv.main()
        except _Stop:
            pass
        assert not (data / "kich-ban-cho" / "2_wi-istanbul.dang-dung").exists(), "duplicate must not be claimed"
        assert (data / "kich-ban-tam-dung" / "2_wi-istanbul.json").exists()
        assert "BO-TRUNG" in (nas / "07_NHAT_KY" / "xoay-vong.log").read_text(encoding="utf-8")
    finally:
        (xv.path_of, hang_cho.path_of, xv.NAS, kiem_nhac.safe_tracks, kiem_nhac.report, bao_zalo.gui, xv.time.sleep,
         sys.argv) = saved
        shutil.rmtree(tmp, ignore_errors=True)
    print("OK đội dựng: không có nhạc hợp lệ thì giữ hàng và ghi nhật ký (không còn lỗi PosixPath), tập trùng bị gác")


def main() -> None:
    test_guard()
    test_xoay_vong_music_hold_and_dup()


if __name__ == "__main__":
    main()
