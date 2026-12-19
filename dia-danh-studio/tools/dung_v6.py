"""Build Giza v6 (style v2) into output/VIDEO-MAU/kim-tu-thap-giza/ban-6/.

  python tools/dung_v6.py --thu 2      # quick test: first 2 segments only
  python tools/dung_v6.py              # full video + shorts + phone copy + contact sheet + kit
"""
import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio import assemble, beats, du_an, eeat_check, footage, package, style_v2, voice  # noqa: E402
from studio.common import get_channel, load_env, log, path_of, write_json  # noqa: E402


PIC_KEYS = ("shot_type", "query", "source", "match", "cluster", "exclude")


def build_shorts(script, v, mood, flt, work, folder, fallback, market="vi"):
    """Shorts open on a hook beat (written for the Short, not cut from the middle of the video):
    flash + boom + big text in the first second, faster voice, 3 quick cuts."""
    (folder / "shorts").mkdir(exist_ok=True)
    meta = []
    for k, sh in enumerate(script.get("shorts", []), 1):
        beats_list = [dict(script["segments"][si]["beats"][bi]) for si, bi in sh["pick"]]
        for b in beats_list:
            b.pop("music_in", None)
            b.pop("sfx", None)
            b["fx"] = [f for f in b.get("fx", []) if f["type"] != "chapter"]
        hook = sh.get("hook")
        if hook:
            hb = {"text": hook["text"], "overlay": "", "fx": hook.get("fx", [])}
            si, bi = hook.get("like", sh["pick"][0])
            src = script["segments"][si]["beats"][bi]
            hb.update({kk: src[kk] for kk in PIC_KEYS if kk in src})
            beats_list.insert(0, hb)
        first = beats_list[0]
        first["fx"] = [{"type": "flash", "at": 0.0}] + [f for f in first.get("fx", []) if f["type"] != "flash"]
        if not any(f["type"] in ("title", "count", "quote", "strike") for f in first["fx"]):
            first["fx"].append({"type": "title", "text": sh.get("hook_text", sh["title"].upper()), "at": 0.02, "size": "m"})
        first.update({"sfx": "boom", "speed": max(1.08, float(first.get("speed") or 1)), "min_shots": 3, "music_in": True})
        short = {"heading": sh["title"], "beats": beats_list}
        short["narration"] = beats.narration_of(short)
        beats.build([short], v, market, "portrait", mood, flt, work / f"short{k}", folder / "shorts" / f"short_{k}.mp4",
                    folder / "shorts" / f"short_{k}.srt", 36, fallback, style="v2")
        meta.append({"title": sh["title"], "narration": short["narration"]})
    return meta


def cleanup(folder: Path, work: Path) -> None:
    """Keep only finished files. Deletes this video's own temporaries, and only after the finished video plays:
    the work dir (shots, voice takes, temp audio) and the contact-sheet frame dumps. Footage cache is kept for reuse."""
    from studio.common import media_duration
    ok = (folder / "video.mp4").exists() and (media_duration(folder / "video.mp4") or 0) > 30
    if not ok:
        log("Chưa dọn: video hoàn thành chưa kiểm được, giữ lại tệp tạm để sửa.")
        return
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(folder / "_frames", ignore_errors=True)
    for f in folder.glob("**/*.tmp"):
        f.unlink(missing_ok=True)
    log("Đã dọn tệp tạm của video này (giữ video, Shorts, bản điện thoại, kịch bản, ghi nguồn).")


def main():
    load_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--thu", type=int, default=0, help="only the first N segments (test)")
    ap.add_argument("--script", default=str(ROOT / "samples" / "kim-tu-thap-giza.v6.vi.json"))
    ap.add_argument("--channel", default="bi-an")
    ap.add_argument("--out", default="VIDEO-MAU/kim-tu-thap-giza/ban-6")
    ap.add_argument("--landmark", default="Great Pyramid of Giza")
    ap.add_argument("--country", default="Egypt")
    ap.add_argument("--market", default="", help="vi | en | ja (default: script meta.market or vi)")
    ap.add_argument("--chi-shorts", action="store_true", help="rebuild only the Shorts")
    ap.add_argument("--fallback", default="File:All Gizah Pyramids.jpg", help="picture query used when a beat finds nothing")
    args = ap.parse_args()
    t0 = time.time()
    script = json.loads(Path(args.script).read_text(encoding="utf-8"))
    channel = get_channel(args.channel)
    market = args.market or script.get("meta", {}).get("market", "vi")
    folder = path_of("output") / args.out
    if args.thu:
        folder = folder.parent / (folder.name + f"-thu{args.thu}")
        script["segments"] = script["segments"][: args.thu]
    work = du_an.home("_work", folder.name)   # fast local disk for temp shots
    folder.mkdir(parents=True, exist_ok=True)
    v = voice.voice_for(channel, market)
    flt = footage.tag_filter(args.country)
    mood = channel.get("music_mood", "")
    for seg in script["segments"]:
        seg["narration"] = beats.narration_of(seg)
    write_json(folder / "script.json", script)
    report = eeat_check.check(script, channel, market, {"notes": " ".join(f["source_url"] for f in script["facts"]),
                                                       "sources": []})
    log(f"Tự kiểm: {report['status']} {report['issues'] or ''}")
    if args.chi_shorts:
        build_shorts(script, v, mood, flt, work, folder, args.fallback, market)
        shutil.rmtree(work, ignore_errors=True)
        log(f"XONG SHORTS: {folder / 'shorts'}")
        return
    res = beats.build(script["segments"], v, market, "landscape", mood, flt, work / "long", folder / "video.mp4",
                      folder / "subtitles.srt", 70, args.fallback, style="v2")
    log(f"Video dài xong sau {(time.time() - t0) / 60:.1f} phút: {res['stats']}")
    slug = script.get("meta", {}).get("slug") or folder.name
    phone = style_v2.phone_copy(folder / "video.mp4", folder / "xem-tren-dien-thoai" / f"{slug}-720p.mp4")
    style_v2.phone_copy(folder / "video.mp4", folder / "xem-tren-dien-thoai" / f"{slug}-gui-nhanh.mp4", max_mb=18,
                        height=480)  # one file under 20 MB: the size a thread attachment accepts
    try:
        beats.contact_sheet(folder / "video.mp4", folder / "video_timeline.json", folder / "contact-sheet.jpg")
    except Exception as e:  # noqa: BLE001
        log(f"Contact sheet lỗi: {e}")
    if args.thu:
        log(f"XONG THỬ: {phone}")
        return
    # thumbnail
    assemble.thumbnail(res["first_asset"], script["thumbnail_text"], channel.get("thumbnail_style", {}),
                       folder / "thumbnail.jpg", "latin")
    shorts_meta = build_shorts(script, v, mood, flt, work, folder, args.fallback, market)
    chapter_rows = package.chapters(res["seg_starts"], [s["heading"] for s in script["segments"]])
    desc = package.description(script, market, chapter_rows, package.credits_of(res["credits"]))
    music_credit = path_of("music") / "GHI-CONG-NHAC.txt"
    # anh 17/12 (Content ID on a CC BY track): CC BY requires the music credit IN the YouTube description, not only in
    # CREDITS.txt; it is also the evidence a dispute needs. Credit exactly the tracks this video's mix used.
    try:
        used = set(re.findall(r'[\w./-]+\.mp3', (folder / "video_mix.json").read_text(encoding="utf-8")))
        rows = music_credit.read_text(encoding="utf-8").splitlines() if music_credit.exists() else []
        music_lines = []
        for u in used:
            rel = "/".join(Path(u).parts[-2:])
            hit = next((r for r in rows if r.startswith(rel + " |")), None)
            if hit:
                _, who, lic, url = [x.strip() for x in hit.split("|")[:4]]
                music_lines.append(f"{who} — {lic} — {url}")
        if music_lines:
            desc += "\n\nMusic:\n" + "\n".join(sorted(music_lines))
    except OSError:
        pass
    package.write_kit(folder, script, market, report, desc, shorts_meta)
    lines = ["Tư liệu hình: xem phần ghi công trong DANG-BAI.txt.",
             "Phông chữ: Be Vietnam Pro (SIL Open Font License 1.1).",
             "Hiệu ứng âm thanh: tự tạo bằng ffmpeg."]
    if music_credit.exists():
        lines.append("Nhạc nền (Openverse):\n" + music_credit.read_text(encoding="utf-8"))
    (folder / "CREDITS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(folder / "edit-stats.json", {"long": res["stats"], "minutes": round((time.time() - t0) / 60, 1)})
    cleanup(folder, work)
    log(f"XONG sau {(time.time() - t0) / 60:.1f} phút: {folder}")


if __name__ == "__main__":
    main()
