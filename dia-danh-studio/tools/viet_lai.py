"""Rewrite already-built episodes whose facts came only from Wikipedia (anh 17/12: 'xử lý vấn đề đi').

For each topic: fresh research (Wikipedia + official site + Wikivoyage), write and gate the script as the writer does,
and only when the new script passes: keep the old script in kich-ban-tam-dung (with the reason), rename the old video
folder to <name>.ban-cu, and drop the new script in the intake folder so it is checked and built like any other.
Nothing is deleted. Usage: .venv/bin/python tools/viet_lai.py before-you-visit/2026-12-17_byv-paris ...
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from studio.common import load_env, path_of  # noqa: E402

REASON = "Viết lại 17/12: bản cũ chỉ dùng nguồn Wikipedia (CAN-SUA); bản mới thêm trang chính thức và Wikivoyage."


def topic_for(folder: Path) -> dict:
    """Topic of a built episode folder (05_DAU_RA/KENH/<channel>/<date>_<slug>), from its own script."""
    import day_chuyen as D
    sc = next((folder / n for n in ("script.json", "kich-ban.en.json") if (folder / n).exists()), None)
    s = json.loads(sc.read_text(encoding="utf-8")) if sc else {}
    m = s.get("meta", {})
    tid = m.get("topic_id") or folder.name.split("_", 1)[1]
    channel = m.get("plan_channel") or folder.parent.name
    topics = json.loads((path_of("data") / "de-tai.json").read_text(encoding="utf-8"))
    t = next((x for x in topics if x["id"] == tid), None) or {
        "id": tid, "place": m.get("landmark") or tid, "angle": s.get("title", ""), "channel": channel}
    t = dict(t)
    ch = D.CHANNELS[t["channel"]]
    t.update({"build_channel": ch[0], "channel_style": ch[1]})
    return t


def archive_old(tid: str, folder: Path) -> None:
    """Keep everything: old scripts → kich-ban-tam-dung (with the reason), old video folder → <name>.ban-cu."""
    data = path_of("data")
    stop = data / "kich-ban-tam-dung"
    for q in ("kich-ban-da-dung", "kich-ban-cho"):
        for p in (data / q).glob(f"*_{tid}.*"):
            shutil.move(str(p), stop / p.name)
            if p.suffix == ".json":
                (stop / f"{p.stem}.LY-DO.txt").write_text(REASON + "\n", encoding="utf-8")
    if folder.is_dir():
        folder.rename(folder.with_name(folder.name + ".ban-cu"))


def main(folders: list[str]) -> None:
    load_env()
    import day_chuyen as D
    kenh = path_of("output") / "KENH"
    for f in folders:
        folder = kenh / f
        t = topic_for(folder)
        tid = t["id"]
        work = path_of("data") / "day-chuyen" / tid
        r = work / "research.json"
        if r.exists():
            r.rename(work / "research.wiki-cu.json")
        D.log(f"VIẾT LẠI {f}: {t['place']} (nguồn mới)")
        try:
            res = D.do_topic(t, build=False)
        except Exception as e:  # noqa: BLE001
            D.log(f"[{tid}] viết lại LỖI: {e}")
            continue
        if res == "da-viet":
            archive_old(tid, folder)
            D.log(f"[{tid}] viết lại xong, bản cũ giữ ở kich-ban-tam-dung và {folder.name}.ban-cu")
        else:
            D.log(f"[{tid}] viết lại CHƯA ĐẠT ({res}), giữ nguyên bản cũ")


if __name__ == "__main__":
    main(sys.argv[1:])
