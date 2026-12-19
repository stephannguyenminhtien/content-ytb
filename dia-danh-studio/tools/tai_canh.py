"""Fetch team: downloads the real footage for every script that passed the storyboard gate, BEFORE the builder
reaches it, so the builder only renders.

Queue:   06_DU_LIEU/kich-ban-cho/*.json         (written by the writer team or by Claude, already gate-checked)
Marker:  06_DU_LIEU/kich-ban-cho/<stem>.tai-xong  (JSON: clips ready per beat; the builder prefers marked scripts)

It uses the same search + download code as the builder (same cache), so the builder's own lookups become cache
hits. Rate limits are shared across all processes (studio.footage.shared_pace): Wikimedia 1 request / 3 s,
Pixabay API 1 request / 0.8 s. Pixabay video files come from its CDN (no API quota).

  python tools/tai_canh.py            # loop forever
  python tools/tai_canh.py --mot      # one pass, then exit
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import footage  # noqa: E402
from studio.common import load_env, path_of  # noqa: E402

PER_ITEM = 6          # clips per cluster item (the builder uses ~3–4 per beat, spread over the cluster)
from studio.goc import goc as _goc  # noqa: E402
NAS_LOG = _goc() / "07_NHAT_KY" / "tai-canh.log"


def say(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    try:
        with NAS_LOG.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def items_of(beat: dict) -> list[dict]:
    out = []
    for it in beat.get("cluster") or [{}]:
        it = {"query": it.get("query") or beat.get("query", ""), "source": it.get("source") or beat.get("source", "any"),
              "match": it.get("match") or beat.get("match"), "exclude": (it.get("exclude") or []) + (beat.get("exclude") or []),
              "alt": it.get("alt")}
        q = it["query"] or ""
        if not it.get("alt") and it["source"] in ("wikimedia", "any") and not q.lower().startswith(("file:", "category:")):
            it["alt"] = [{"query": q, "source": "openverse", "match": it.get("match")}]
        if q:
            out.append(it)
    return out


def fetch(job: Path) -> dict:
    s = json.loads(job.read_text(encoding="utf-8"))
    flt = footage.tag_filter(s.get("meta", {}).get("country", ""))
    t0 = time.time()
    done: dict[str, bool] = {}
    beats = [b for g in s["segments"] for b in g["beats"]]
    heading_of = [g.get("heading", "") for g in s["segments"] for _ in g["beats"]]
    ready_beats, videos = 0, 0
    shot_list = []  # anh 17/12: footage fetched by the script's shot list, cluster by cluster, written out for the edit
    for bi, b in enumerate(beats):
        got = 0
        row = {"cum": heading_of[bi], "cau": bi + 1, "loi": b.get("text", "")[:120], "canh": []}
        shot_list.append(row)
        for it in items_of(b):
            key = json.dumps([it["query"], it["source"], it["match"]], sort_keys=True)
            cands = footage.beat_candidates(it, flt)
            cands = sorted(cands, key=lambda c: c.get("kind") != "video")[:PER_ITEM]
            for c in cands:
                if c["id"] not in done:
                    a = footage.download_asset(c)
                    done[c["id"]] = bool(a)
                    videos += bool(a) and c.get("kind") == "video"
                got += done[c["id"]]
                if done[c["id"]]:
                    row["canh"].append({"tim": it["query"], "clip": c["id"], "loai": c.get("kind"), "nguon": c.get("source")})
            _ = key
        ready_beats += got > 0
    res = {"script": job.name, "beats": len(beats), "beats_ready": ready_beats, "clips": sum(done.values()),
           "video_clips": videos, "failed": sum(not v for v in done.values()), "minutes": round((time.time() - t0) / 60, 1),
           "at": f"{dt.datetime.now():%Y-%m-%d %H:%M}"}
    job.with_suffix(".danh-sach-canh").write_text(json.dumps(shot_list, ensure_ascii=False, indent=1), encoding="utf-8")
    job.with_suffix(".tai-xong").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mot", action="store_true")
    args = ap.parse_args()
    q = path_of("data") / "kich-ban-cho"
    q.mkdir(parents=True, exist_ok=True)
    while True:
        if (path_of("data") / "DUNG.flag").exists() or (path_of("data") / "DUNG-fetcher.flag").exists():
            time.sleep(120)
            continue
        try:  # drop folder → automatic review → build queue (no Claude)
            sys.path.insert(0, str(ROOT / "tools"))
            import kiem_hinh
            kiem_hinh.ra_soat_all()
        except Exception as e:  # noqa: BLE001
            say(f"Rà soát tự động lỗi: {type(e).__name__}: {str(e)[:150]}")
        todo = [j for j in sorted(q.glob("*.json")) if not j.with_suffix(".tai-xong").exists()]
        if not todo:
            if args.mot:
                return
            time.sleep(20)
            continue
        job = todo[0]
        say(f"BẮT ĐẦU tải cảnh: {job.name}")
        try:
            r = fetch(job)
            say(f"XONG {job.name}: {r['beats_ready']}/{r['beats']} câu có cảnh, {r['clips']} clip "
                f"({r['video_clips']} video), {r['failed']} lỗi, {r['minutes']} phút")
        except Exception as e:  # noqa: BLE001
            say(f"LỖI {job.name}: {type(e).__name__}: {str(e)[:200]} (bỏ qua, máy dựng sẽ tự tải phần còn thiếu)")
            job.with_suffix(".tai-xong").write_text(json.dumps({"error": str(e)[:300]}), encoding="utf-8")
        if args.mot and len(todo) == 1:
            return


if __name__ == "__main__":
    main()
