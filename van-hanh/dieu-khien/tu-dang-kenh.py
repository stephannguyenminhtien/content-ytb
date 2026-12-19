#!/usr/bin/env python3
"""Post to <Tên kênh> on anh's rhythm (19/12/2026):
one long video every 3 days; on the 2 days in between, one Short a day. At most 1 post a day.

Picks only episodes the old pipeline marked ready (_SAN-SANG-DANG.txt), never
_CAN-XEM / _CAN-SUA, never anything with background music (video_mix.json /
shorts/short_N_mix.json "music"), never anything already posted (da-dang.json).
Shorts of episodes whose long video is already up go first. Uploads public through
dang-video.js, logs to tu-dang.log, tells anh on Zalo each time.

  tu-dang-kenh.py         post today's item (if one qualifies and nothing was posted today)
  tu-dang-kenh.py --thu   print status of every episode and the plan for the next 6 days
"""
import subprocess as _sp, sys as _sys, pathlib as _pl  # cổng khoá: thiếu khoá thì dừng
_r = _sp.run([_sys.executable, "-m", "studio.kiem_khoa"], cwd=_pl.Path(__file__).resolve().parents[2] / "dia-danh-studio")
if _r.returncode: raise SystemExit(78)
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHANNEL_DIR = Path("/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/05_DAU_RA/KENH/before-you-visit")
OLD_SYSTEM = Path.home() / "DIA_DANH_STUDIO" / "he-thong-loi-kenh-ytb" / "dia-danh-studio"
POSTED = HERE / "da-dang.json"
LOG = HERE / "tu-dang.log"
NODE = str(Path.home() / "opt" / "node" / "bin" / "node")
PRIVACY = "public"
LONG_EVERY_DAYS = 3
# anh 19/12/2026 06:41: an episode whose ONLY must-fix error is "Toàn bộ nguồn là Wikipedia" may go out.
# Every other rule still applies (export check ĐẠT, no music, no CẦN XEM, no other must-fix error).
WIKI_ONLY = "Toàn bộ nguồn là Wikipedia"


def log(msg: str) -> None:
    with LOG.open("a") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def load_posted() -> list[dict]:
    try:
        return json.loads(POSTED.read_text())
    except Exception:  # noqa: BLE001
        return []


def has_music(mix: Path) -> bool:
    try:
        return bool(json.loads(mix.read_text()).get("music"))
    except Exception:  # noqa: BLE001
        return True  # unknown -> treat as music, skip


def status(d: Path) -> str:
    for name, st in (("_CAN-SUA.txt", "CAN-SUA"), ("_CAN-XEM.txt", "CAN-XEM"), ("_SAN-SANG-DANG.txt", "SAN-SANG-DANG")):
        if (d / name).exists():
            return st
    return "KHONG-DAU"


def must_fix(d: Path) -> list[str]:
    try:
        text = (d / "KIEM-TRA.md").read_text()
    except OSError:
        return ["(không đọc được KIEM-TRA.md)"]
    block = text.split("## Lỗi phải sửa", 1)[1].split("\n## ", 1)[0] if "## Lỗi phải sửa" in text else ""
    return [ln[2:].strip() for ln in block.splitlines() if ln.startswith("- ") and "(không có)" not in ln]


def export_ok(d: Path) -> bool:
    try:
        return "**ĐẠT**" in (d / "KIEM-TRA-XUAT.md").read_text()
    except OSError:
        return False


def episode_ok(d: Path) -> tuple[bool, str]:
    st = status(d)
    if not (d / "DANG-BAI.txt").exists():
        return False, "thiếu DANG-BAI.txt"
    if not export_ok(d):
        return False, "khâu xuất chưa ĐẠT"
    if st == "SAN-SANG-DANG":
        return True, st
    if st == "CAN-SUA" and must_fix(d) == [WIKI_ONLY]:
        return True, "CAN-SUA chỉ vì nguồn Wikipedia (anh cho đăng 19/12)"
    if st == "CAN-SUA":
        return False, "CAN-SUA: " + "; ".join(must_fix(d))[:120]
    return False, st


def cat_dong(text: str, gioi_han: int = 4900) -> str:
    """Cắt mô tả ở cuối một dòng trọn vẹn (YouTube giới hạn 5000 ký tự; DANG-BAI có khi bị cắt giữa dòng)."""
    text = text.strip()
    if len(text) < gioi_han - 50:
        return text
    lines = text[:gioi_han].splitlines()
    if lines and not lines[-1].rstrip().endswith("/") and "http" not in lines[-1]:
        lines = lines[:-1]
    return "\n".join(lines).rstrip()


def parse_dang_bai(d: Path) -> dict:
    text = (d / "DANG-BAI.txt").read_text()
    parts = text.split("=== SHORT")
    long_part = parts[0]
    # 19/12: chỉ tách theo các mục viết HOA của DANG-BAI (trước đây "Chapters:"/"Sources:" cũng bị coi là mục → mô tả bị cắt còn 1 câu)
    sections = re.split(r"^([A-ZÀ-Ỹ][A-ZÀ-ỸĐ ()/]*(?:\(tags\)|\([^)]*\))?):\s*$", long_part, flags=re.M)
    sec = {sections[i].strip(): sections[i + 1].strip() for i in range(1, len(sections) - 1, 2)}
    m = re.search(r"Ngôn ngữ video:\s*(\w+)", long_part)
    out = {
        "title": (sec.get("TIÊU ĐỀ") or "").splitlines()[0].strip() if sec.get("TIÊU ĐỀ") else "",
        "description": cat_dong(sec.get("MÔ TẢ", "")),
        "tags": [t.strip() for t in sec.get("THẺ (tags)", "").replace("\n", ",").split(",") if t.strip()],
        "language": m.group(1) if m else "en",
        "shorts": {},
    }
    for p in parts[1:]:
        n = re.match(r"\s*(\d+)", p)
        t = re.search(r"^Tiêu đề:\s*(.+)$", p, flags=re.M)
        ds = re.search(r"^Mô tả:\s*(.+)$", p, flags=re.M)
        if n and t:
            out["shorts"][int(n.group(1))] = {"title": t.group(1).strip(), "description": ds.group(1).strip() if ds else ""}
    return out


# ---- 19/12: mô tả bỏ "Sources"/"Footage credits", thay bằng hashtag đang thịnh hành (chủ kênh chốt) ----
BO_MUC = ("Sources:", "Footage credits:")
HASHTAG_CHUNG = {"#travel", "#traveltips", "#travelguide", "#travelvlog", "#europetravel", "#asiatravel",
                 "#bucketlist", "#citybreak", "#wanderlust", "#christmasmarket", "#solotravel", "#travelplanning"}
HASHTAG_BO = {"#shorts", "#short", "#viral", "#fyp", "#foryou", "#vlog", "#trending", "#subscribe", "#youtube",
              "#explore", "#explorepage", "#reels", "#tiktok"}


def bo_nguon(desc: str) -> str:
    """Bỏ các khối Sources:/Footage credits: (dòng tiêu đề + các dòng "- ..." và dòng trống theo sau)."""
    out, bo = [], False
    for ln in desc.splitlines():
        if ln.strip() in BO_MUC:
            bo = True
            continue
        if bo and (ln.startswith("- ") or not ln.strip()):
            continue
        bo = False
        out.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _token(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace(" travel", ""))


def _camel(s: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[^A-Za-z0-9]+", s) if w)


def chu_de(info: dict) -> tuple[str, str]:
    """(thành phố, quốc gia) suy từ thẻ của DANG-BAI."""
    tags = info.get("tags") or []
    if not tags:
        return "", ""
    city = re.sub(r"\s+(travel|tourism)(\s+guide|\s+tips)?$", "", tags[0].strip(), flags=re.I)
    country = ""
    for t in tags[1:]:
        m = re.match(r"^([A-Z][A-Za-z ]+?)\s+(travel|tourism)\b", t.strip())
        if m and m.group(1).lower() != city.lower():
            country = m.group(1)
            break
    return city, country


def co_nhu_cau(cum: str, cache: dict) -> bool:
    """Cụm từ có người tìm thật trên YouTube không (gợi ý tìm kiếm của YouTube trả lại đúng cụm đó)."""
    k = cum.lower()
    if k in cache:
        return cache[k]
    import urllib.parse, urllib.request  # noqa: E401, PLC0415
    ok = False
    try:
        url = "https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q=" + urllib.parse.quote(k)
        with urllib.request.urlopen(url, timeout=10) as r:
            ok = k in [x.lower() for x in json.loads(r.read().decode("utf-8", "replace"))[1]]
    except Exception:  # noqa: BLE001
        ok = False
    cache[k] = ok
    return ok


def hashtags(d: Path, info: dict, so: int = 5) -> list[str]:
    """19/12 chuẩn SEO: 5 hashtag = địa danh, 2 tag địa danh+chủ đề có người tìm thật, ngách quốc gia/chủ đề, thương hiệu kênh.
    3 tag đầu (hiện trên tiêu đề) là tag tìm kiếm mạnh nhất. Kiểm nhu cầu bằng gợi ý tìm kiếm YouTube, lưu <tập>/hashtag.json."""
    city, country = chu_de(info)
    if not city:
        return ["#TravelTips", "#TravelGuide", "#BeforeYouVisit"]
    cache_f = d / "hashtag.json"
    try:
        cache = json.loads(cache_f.read_text()).get("nhu_cau", {})
    except Exception:  # noqa: BLE001
        cache = {}
    chon = ["#" + _camel(city)]
    for cum in (f"{city} travel tips", f"{city} travel guide", f"{city} travel"):
        if len(chon) >= 3:
            break
        if co_nhu_cau(cum, cache):
            chon.append("#" + _camel(cum))
    if len(chon) < 3:
        chon.append("#" + _camel(f"{city} travel"))
    if country and co_nhu_cau(f"{country} travel", cache):
        chon.append("#" + _camel(f"{country} travel"))
    else:
        chon.append("#TravelTips")
    chon.append("#BeforeYouVisit")  # thương hiệu kênh (series)
    try:
        cache_f.write_text(json.dumps({"at": datetime.now().isoformat(timespec="seconds"), "chon": chon[:so],
                                       "nhu_cau": cache}, ensure_ascii=False, indent=1))
    except OSError:
        pass
    return chon[:so]


def dong_dau(mo_ta: str, city: str, vi: bool = False) -> str:
    """Đưa từ khoá chính vào dòng đầu mô tả (SEO)."""
    if not city or not mo_ta.strip():
        return mo_ta
    dau, _, sau = mo_ta.partition("\n")
    if city.lower() in dau.lower() and ("travel" in dau.lower() or "du lịch" in dau.lower()):
        return mo_ta
    lead = f"Kinh nghiệm du lịch {city} cho người đi lần đầu: " if vi else f"{city} travel tips for first-timers: "
    dau = lead + dau[:1].lower() + dau[1:]
    return dau + ("\n" + sau if sau else "")

VI_TIEN_TO = ("#dulich", "#khampha", "#vanhoa", "#amthuc")


def hashtags_vi(d: Path, info: dict, so: int = 3) -> list[str]:
    """Hashtag tiếng Việt đang thịnh hành (thị trường xem nhiều nhất là VN): video VN 60 ngày cho "du lịch <thành phố>"."""
    tags = info.get("tags") or []
    if not tags:
        return []
    chu_de_ = chu_de(info)[0] or tags[0].strip()
    cache = d / "hashtag-vi.json"
    data = None
    try:
        c = json.loads(cache.read_text())
        if (datetime.now() - datetime.fromisoformat(c["at"])).days < 7:
            data = c
    except Exception:  # noqa: BLE001
        pass
    if data is None:
        try:
            raw = subprocess.run([NODE, str(HERE / "hashtag-xu-huong.js"), f"du lịch {chu_de_}", "60", "vi"],
                                 capture_output=True, text=True, timeout=120)
            data = json.loads(raw.stdout.strip().splitlines()[-1])
            if data.get("ok"):
                data["at"] = datetime.now().isoformat(timespec="seconds")
                cache.write_text(json.dumps(data, ensure_ascii=False, indent=1))
        except Exception as e:  # noqa: BLE001
            log(f"hashtag vi: không tìm được ({str(e)[:80]})")
            data = {"hashtags": []}
    chon = [h["tag"].lower() for h in data.get("hashtags", []) if h["tag"].lower().startswith(VI_TIEN_TO)][:so]
    if not chon:
        chon = ["#dulich" + _token(chu_de_)]
    return chon


def ban_viet(d: Path, item: dict, en_desc: str, long_url: str | None = None, tags_vi: list | None = None,
             city: str = "") -> dict | None:
    """19/12: bản dịch tiếng Việt cho mục Ngôn ngữ của YouTube (ngôn ngữ video vẫn là tiếng Anh)."""
    try:
        vi = json.loads((d / "kich-ban.vi.json").read_text())
    except Exception:  # noqa: BLE001
        return None
    intro = (vi.get("description_intro") or "").strip()
    intro = dong_dau(intro, city, vi=True)
    if item["kind"] == "dai":
        rest = en_desc.split("\n\n", 1)[1] if "\n\n" in en_desc else ""
        for a, b in (("Chapters:", "Các phần:"), ("Sources:", "Nguồn:"), ("Footage credits:", "Nguồn cảnh quay:"),
                     ("Music:", "Nhạc:")):
            rest = rest.replace(a, b)
        srt = d / "subtitles_vi.srt"
        body = (intro + "\n\n" + rest).rstrip()
        dong = body.splitlines()
        if dong and dong[-1].startswith("#") and tags_vi:  # thay dòng hashtag tiếng Anh bằng hashtag cho người Việt
            body = "\n".join(dong[:-1]).rstrip()
        if tags_vi:
            body += "\n\n" + " ".join(tags_vi)
        return {"title": vi.get("title") or "", "description": cat_dong(body),
                "srt": str(srt) if srt.exists() else None}
    n = item["short"]
    shorts = vi.get("shorts") or []
    t = shorts[n - 1].get("title") if len(shorts) >= n else None
    if not t:
        return None
    desc = (intro + "\n\n" + " ".join(tags_vi or []) + " #Shorts").strip()
    if long_url:
        desc = f"Video đầy đủ: {long_url}\n\n{desc}"
    srt = d / "shorts" / f"short_{n}_vi.srt"
    return {"title": f"{t} #Shorts", "description": desc, "srt": str(srt) if srt.exists() else None}


def nhac_giong_viet(d: Path, video_id: str, title: str) -> str:
    """Tin Zalo nhắc anh tải giọng Việt (YouTube không cho tải bản âm thanh qua API)."""
    return (f"🎧 Tải giọng Việt cho video: {title}\n"
            f"1) Mở https://studio.youtube.com/video/{video_id}/translations\n"
            f"2) Thêm ngôn ngữ → Tiếng Việt → mục Âm thanh bấm Thêm\n"
            f"3) Chọn file: {d / 'audio_vi.m4a'}\n"
            f"(NAS: \\\\NAS_IP\\NAS_DATA\\{str(d.relative_to(Path('/Volumes/NAS_DATA'))).replace('/', chr(92))})")


def inventory() -> tuple[list[dict], list[dict], list[dict]]:
    """All episodes with status, plus ready long items and ready short items."""
    posted = {(p["folder"], p.get("kind", "dai"), p.get("short")) for p in load_posted()}
    long_posted = {p["folder"] for p in load_posted() if p.get("kind", "dai") == "dai"}
    episodes, longs, shorts = [], [], []
    dirs = sorted(CHANNEL_DIR.iterdir()) if CHANNEL_DIR.exists() else []
    for d in dirs:
        if not d.is_dir() or ".ban-cu" in d.name or not (d / "video.mp4").exists():
            continue
        ep_ok, st = episode_ok(d)
        long_music = has_music(d / "video_mix.json")
        short_files = sorted((d / "shorts").glob("short_*.mp4")) if (d / "shorts").exists() else []
        ep = {"folder": d.name, "status": st, "music": long_music, "shorts": []}
        if ep_ok and not long_music and (d.name, "dai", None) not in posted:
            longs.append({"folder": d.name, "kind": "dai"})
        for f in short_files:
            n = int(re.findall(r"\d+", f.stem)[0])
            music = has_music(d / "shorts" / f"short_{n}_mix.json")
            ep["shorts"].append({"n": n, "music": music})
            if ep_ok and not music and (d.name, "short", n) not in posted:
                shorts.append({"folder": d.name, "kind": "short", "short": n, "long_up": d.name in long_posted})
        episodes.append(ep)
    shorts.sort(key=lambda s: (not s["long_up"], s["folder"], s["short"]))
    return episodes, longs, shorts


def day_kind(day: date, posted: list[dict]) -> str:
    longs = [datetime.strptime(p["at"][:10], "%Y-%m-%d").date() for p in posted if p.get("kind", "dai") == "dai"]
    if not longs:
        return "dai"
    gap = (day - max(longs)).days
    if gap == 0:
        return "da-dang"
    return "dai" if gap >= LONG_EVERY_DAYS else "short"


def plan(days: int) -> list[tuple[date, str, dict | None]]:
    """Simulate the next `days` days without touching anything."""
    posted = load_posted()
    _, longs, shorts = inventory()
    longs, shorts = list(longs), list(shorts)
    out = []
    start = date.today() + timedelta(days=1)
    for i in range(days):
        day = start + timedelta(days=i)
        kind = day_kind(day, posted)
        item = None
        if kind == "dai" and longs:
            item = longs.pop(0)
        elif kind == "short" and shorts:
            item = shorts.pop(0)
        if item:
            posted.append({**item, "at": day.isoformat()})
        elif kind == "dai":
            posted.append({"folder": "(trống)", "kind": "dai", "at": day.isoformat()})  # keep the rhythm
        out.append((day, kind, item))
    return out


def label(item: dict | None) -> str:
    if not item:
        return "KHÔNG CÓ GÌ SẴN SÀNG → bỏ qua"
    return item["folder"] + (f" · short {item['short']}" if item["kind"] == "short" else "")


def main() -> int:
    dry = "--thu" in sys.argv
    episodes, longs, shorts = inventory()
    if dry:
        print(f"Thư mục: {CHANNEL_DIR}")
        for e in episodes:
            sm = ", ".join(f"short {s['n']}{' (nhạc)' if s['music'] else ''}" for s in e["shorts"])
            print(f"  {e['folder']}: {e['status']}{' · dài có nhạc nền' if e['music'] else ''}{' · ' + sm if sm else ''}")
        print(f"Sẵn sàng: {len(longs)} video dài, {len(shorts)} short")
        print(f"Hôm nay ({date.today():%d/%m}): {day_kind(date.today(), load_posted())}")
        for day, kind, item in plan(6):
            print(f"  {day:%d/%m}: {'DÀI' if kind == 'dai' else 'SHORT'} — {label(item)}")
        return 0

    posted = load_posted()
    today = date.today()
    if any(p.get("at", "").startswith(today.isoformat()) for p in posted):
        log("bỏ qua: hôm nay đã đăng")
        return 0
    kind = day_kind(today, posted)
    pool = longs if kind == "dai" else shorts
    if not pool:
        log(f"ngày {kind}: không có gì sẵn sàng ({len(episodes)} tập, {len(longs)} dài / {len(shorts)} short đạt)")
        if kind == "dai":  # keep the 3-day rhythm even when nothing was posted
            posted.append({"folder": "(trống)", "kind": "dai", "at": datetime.now().strftime("%Y-%m-%d %H:%M"), "skipped": True})
            POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=2))
        return 0

    item = pool[0]
    d = CHANNEL_DIR / item["folder"]
    info = parse_dang_bai(d)
    long_url = None
    if item["kind"] == "dai":
        ht = hashtags(d, info)
        meta = {"title": info["title"], "description": cat_dong(dong_dau(bo_nguon(info["description"]), chu_de(info)[0]) + "\n\n" + " ".join(ht)), "tags": info["tags"],
                "video": str(d / "video.mp4"), "thumbnail": str(d / "thumbnail.jpg"), "srt": str(d / "subtitles.srt")}
    else:
        n = item["short"]
        s = info["shorts"].get(n, {"title": info["title"], "description": ""})
        title = s["title"] if "#shorts" in s["title"].lower() else f"{s['title']} #Shorts"
        ht = hashtags(d, info)
        base = re.sub(r"\s*#shorts\b", "", s["description"], flags=re.I).strip()
        base = dong_dau(base, chu_de(info)[0])
        desc = f"{base}\n\n{' '.join(ht)} #Shorts".strip()
        long_url = next((p["url"] for p in posted if p["folder"] == item["folder"] and p.get("kind", "dai") == "dai" and p.get("url")), None)
        if long_url:
            desc = f"Full video: {long_url}\n\n{desc}"
        meta = {"title": title, "description": desc, "tags": info["tags"] + ["Shorts"],
                "video": str(d / "shorts" / f"short_{n}.mp4"), "srt": str(d / "shorts" / f"short_{n}.srt")}
    meta.update(language=info["language"], privacy=PRIVACY)
    vi = ban_viet(d, item, meta["description"] if item["kind"] == "dai" else "",
                  long_url if item["kind"] == "short" else None, tags_vi=hashtags_vi(d, info) + ht[:2] + ["#BeforeYouVisit"], city=chu_de(info)[0])
    if vi:
        meta["vi"] = vi

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(meta, f)
    raw = subprocess.run([NODE, str(HERE / "dang-video.js"), f.name], capture_output=True, text=True, timeout=3600)
    Path(f.name).unlink(missing_ok=True)
    try:
        res = json.loads(raw.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        res = {"ok": False, "error": (raw.stderr or "no output")[-300:]}

    sys.path.insert(0, str(OLD_SYSTEM))
    try:
        from studio.bao_zalo import gui  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        def gui(_t: str) -> bool:
            return False

    what = "video dài" if item["kind"] == "dai" else "short"
    if res.get("ok"):
        posted.append({**{k: v for k, v in item.items() if k != "long_up"}, "title": meta["title"], "id": res["id"],
                       "url": res["url"], "at": datetime.now().strftime("%Y-%m-%d %H:%M")})
        POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=2))
        log(f"đã đăng {what} {label(item)} -> {res['url']} ({res.get('privacy')}) {res.get('warnings') or ''}")
        gui(f"📤 Kênh vừa đăng {what}: {meta['title']}\n{res['url']}\n"
            f"Còn sẵn sàng: {len(longs) - (item['kind'] == 'dai')} dài, {len(shorts) - (item['kind'] == 'short')} short")
        if item["kind"] == "dai" and (d / "audio_vi.m4a").exists():  # 19/12 anh chọn: tải tay giọng Việt, máy nhắc qua Zalo
            gui(nhac_giong_viet(d, res["id"], meta["title"]))
        print(res["url"])
    else:
        log(f"LỖI đăng {what} {label(item)}: {res.get('error')}")
        gui(f"⚠️ Tự đăng kênh lỗi ({label(item)}): {str(res.get('error'))[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
