"""Find and download free-licensed footage for each shot (Pexels, Pixabay, Wikimedia Commons).

Only sources whose license allows commercial use + editing. Every asset is logged with its
credit so the description can list them.
"""
from __future__ import annotations

import hashlib
import os
import re
from html import unescape
from pathlib import Path

import requests

from . import du_an
from .common import load_settings, log, path_of, read_json, write_json

UA = {"User-Agent": "DiaDanhStudio/1.0 (local video production tool; low-volume, paced requests)"}

SHOT_MODIFIERS = {
    "aerial": ["aerial drone", "drone"],
    "wide": ["wide view", "landscape"],
    "medium": [""],
    "close": ["close up"],
    "detail": ["detail close up", "close up"],
    "beauty": ["sunset timelapse", "cinematic"],
}


def _cache_dir() -> Path:
    d = path_of("cache") / "footage"
    d.mkdir(parents=True, exist_ok=True)
    return d


WM_MIN_INTERVAL = 3.0      # Wikimedia: at most 1 request every 3 seconds (API and upload)
WM_THUMB = 1920            # standard thumbnail width requested from upload.wikimedia.org
_wm_last = [0.0]


def shared_pace(name: str, gap: float) -> None:
    """Rate limit shared by ALL studio processes (writer, fetcher, builder): one timestamp file per host,
    guarded by an exclusive file lock, so running teams in parallel never doubles the request rate."""
    import fcntl
    import time
    f = du_an.home("_tmp", f".pace-{name}")  # local disk: flock on the SMB share fails (EAGAIN)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        try:
            last = float(fh.read().strip() or 0)
        except ValueError:
            last = 0.0
        wait = last + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        fh.seek(0)
        fh.truncate()
        fh.write(f"{time.time():.3f}")
        fh.flush()
        fcntl.flock(fh, fcntl.LOCK_UN)


def _wm_pace() -> None:
    shared_pace("wikimedia", WM_MIN_INTERVAL)


def _retry_after(r, attempt: int) -> float:
    """Seconds to wait after HTTP 429: honour Retry-After (seconds or HTTP date), else 30/60/120 s."""
    wait = (r.headers.get("retry-after") or "").strip()
    if wait.isdigit():
        secs = float(wait)
    else:
        secs = 0.0
        if wait:
            try:
                from email.utils import parsedate_to_datetime
                import datetime as _dt
                secs = (parsedate_to_datetime(wait) - _dt.datetime.now(_dt.timezone.utc)).total_seconds()
            except (TypeError, ValueError):
                secs = 0.0
    return min(max(secs, 30.0 * (2 ** attempt)), 600.0)


def _download(url: str, suffix: str) -> Path | None:
    name = hashlib.sha1(url.encode()).hexdigest()[:20] + suffix
    dest = _cache_dir() / name
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    import random
    import time
    wiki = "wikimedia.org" in url
    for attempt in range(4):
        try:
            if wiki:
                _wm_pace()
            with requests.get(url, headers=UA, stream=True, timeout=(10, 30)) as r:
                if r.status_code == 429 and attempt < 3 and os.environ.get("STUDIO_WM_FAST") != "1":
                    pause = _retry_after(r, attempt)
                    log(f"Wikimedia 429, chờ {pause:.0f} giây theo Retry-After rồi thử lại ({attempt + 1}/3)")
                    time.sleep(pause)
                    continue
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + f".{os.getpid()}.part")  # unique: fetcher and builder may fetch the same clip
                t0 = time.time()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                        if time.time() - t0 > 180:
                            raise requests.ConnectionError("tải quá 180 giây (đường truyền treo)")
                tmp.replace(dest)
            return dest
        except requests.RequestException as e:
            if attempt == 3:
                log(f"Tải lỗi {url[:80]}: {e}")
                return None
            time.sleep(random.uniform(2, 5))
    return None


def _pexels(query: str, orientation: str, n: int, min_w: int) -> list[dict]:
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    r = requests.get("https://api.pexels.com/videos/search",
                     params={"query": query, "per_page": n, "orientation": orientation},
                     headers={"Authorization": key, **UA}, timeout=30)
    if r.status_code != 200:
        return []
    out = []
    for v in r.json().get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("width") and f.get("file_type") == "video/mp4"]
        files = [f for f in files if max(f["width"], f["height"]) >= min_w] or files
        if not files:
            continue
        best = min(files, key=lambda f: abs(max(f["width"], f["height"]) - 1920))
        out.append({"id": f"pexels-{v['id']}", "kind": "video", "url": best["link"],
                    "credit": f"{v.get('user', {}).get('name', 'Pexels')} / Pexels",
                    "page": v.get("url", ""), "license": "Pexels License", "duration": v.get("duration", 0)})
    return out


_GENERIC = {"aerial", "drone", "wide", "view", "landscape", "close", "up", "detail", "sunset", "timelapse",
            "cinematic", "from", "above", "the", "of", "and", "night", "panorama", "side", "base", "corner",
            "great", "ancient", "text", "model", "entrance", "desert", "blocks", "casing", "masonry"}


def _anchors(query: str) -> list[str]:
    """Words a stock clip's tags must mention: proper nouns of the query, else its non-generic words."""
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z-]+", query) if w.lower() not in _GENERIC]
    strong = [w for w in words if w[0].isupper() or len(w) >= 6]   # proper nouns + specific nouns
    return [w.lower()[:5] for w in (strong or words)]


def _relevant(tags: str, query: str) -> bool:
    anchors = _anchors(query)
    tags = tags.lower()
    return not anchors or any(a in tags for a in anchors)


def _pixabay(query: str, orientation: str, n: int, min_w: int) -> list[dict]:
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        raise requests.RequestException("chưa có PIXABAY_API_KEY")
    shared_pace("pixabay-api", 0.8)
    r = requests.get("https://pixabay.com/api/videos/",
                     params={"key": key, "q": query[:100], "per_page": 20, "safesearch": "true"},
                     headers=UA, timeout=30)
    if r.status_code != 200:
        return []
    out = []
    for h in r.json().get("hits", []):
        if not _relevant(h.get("tags", ""), query):  # Pixabay returns loose matches (generic drone clips)
            continue
        vids = h.get("videos", {})
        pick = vids.get("large") if vids.get("large", {}).get("url") else vids.get("medium")
        if not pick or not pick.get("url"):
            continue
        w, hgt = pick.get("width", 0), pick.get("height", 0)
        if orientation == "portrait" and w > hgt * 1.2:
            pass  # still usable: assembler crops to vertical
        out.append({"id": f"pixabay-{h['id']}", "kind": "video", "url": pick["url"],
                    "credit": f"{h.get('user', 'Pixabay')} / Pixabay", "page": h.get("pageURL", ""),
                    "license": "Pixabay Content License", "duration": h.get("duration", 0)})
    return out[:n]


def _wikimedia(query: str, orientation: str, n: int, min_w: int) -> list[dict]:
    allowed = [a.lower() for a in load_settings()["footage"]["allowed_licenses"]]
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": n * 2, "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": 1920,
    }
    try:
        r = requests.get("https://commons.wikimedia.org/w/api.php", params=params, headers=UA, timeout=30)
        pages = r.json().get("query", {}).get("pages", {}).values()
    except (requests.RequestException, ValueError):
        return []
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "").lower()
        if not any(lic.startswith(a) for a in allowed) or "nc" in lic or "nd" in lic:
            continue
        if info.get("width", 0) < min_w:
            continue
        artist = re.sub(r"<[^>]+>", "", unescape(meta.get("Artist", {}).get("value", "Unknown"))).strip()
        out.append({"id": f"wm-{p.get('pageid')}", "kind": "image",
                    "url": info.get("thumburl") or info.get("url"),
                    "credit": f"{artist} / Wikimedia Commons ({meta.get('LicenseShortName', {}).get('value', '')})",
                    "page": info.get("descriptionurl", ""), "license": lic, "duration": 0})
        if len(out) >= n:
            break
    return out


PROVIDERS = {"pexels": _pexels, "pixabay": _pixabay, "wikimedia": _wikimedia}


def search(query: str, orientation: str) -> list[dict]:
    s = load_settings()["footage"]
    cache = _cache_dir() / "search" / (hashlib.sha1(f"{query}|{orientation}".encode()).hexdigest()[:16] + ".json")
    hit = read_json(cache)
    if hit is not None and not (provider in ("pixabay", "pexels") and not hit):  # empty stock result = no key back then
        return hit
    results = []
    for name in s["providers"]:
        try:
            results += PROVIDERS[name](query, orientation, s["per_query"], s["min_width"])
        except requests.RequestException as e:
            log(f"{name} lỗi: {e}")
    write_json(cache, results)
    return results


def find_for_shot(shot: dict, landmark: str, orientation: str, used: set[str]) -> dict | None:
    """Try progressively broader queries until an unused asset is found; download it."""
    mods = SHOT_MODIFIERS.get(shot["shot_type"], [""])
    q = shot["query"].strip()
    attempts = [f"{q} {m}".strip() for m in mods] + [q] + [f"{landmark} {m}".strip() for m in mods] + [landmark]
    seen_q = set()
    for query in attempts:
        if query in seen_q:
            continue
        seen_q.add(query)
        for cand in search(query, orientation):
            if cand["id"] in used:
                continue
            suffix = ".mp4" if cand["kind"] == "video" else ".jpg"
            path = _download(cand["url"], suffix)
            if path:
                used.add(cand["id"])
                return {**cand, "path": str(path), "shot_type": shot["shot_type"], "query": query}
    log(f"Không tìm được cảnh: {shot['shot_type']} — {q}")
    return None


def gather(segments: list[dict], landmark: str, orientation: str) -> list[list[dict]]:
    """For every segment, return its shot cluster (list of downloaded assets, in edit order)."""
    used: set[str] = set()
    clusters = []
    for seg in segments:
        cluster = []
        for shot in seg["shots"]:
            asset = find_for_shot(shot, landmark, orientation, used)
            if asset:
                cluster.append(asset)
        clusters.append(cluster)
    return clusters


# =====================================================================================
# Beat-level search (script format with `beats`): every asset must show the beat's subject.
# =====================================================================================
import json as _json
import random as _random
import time as _time

_WM_API = "https://commons.wikimedia.org/w/api.php"


def _wm_get(params: dict) -> dict:
    """Commons API, paced to 1 request / 3 s; on 429 waits for Retry-After; retries 'search too busy'."""
    for attempt in range(4):
        _wm_pace()
        try:
            r = requests.get(_WM_API, params=params, headers=UA, timeout=(10, 30))
        except requests.RequestException as e:
            log(f"Wikimedia lỗi mạng: {e}")
            _time.sleep(_random.uniform(2, 5))
            continue
        if r.status_code == 429:
            if os.environ.get("STUDIO_WM_FAST") == "1":  # blocked: give up at once, other sources take over
                raise requests.ConnectionError("Wikimedia 429 (chế độ nhanh: bỏ qua)")
            pause = _retry_after(r, attempt)
            log(f"Wikimedia API 429, chờ {pause:.0f} giây")
            _time.sleep(pause)
            continue
        try:
            data = r.json()
        except ValueError:
            return {}
        if data.get("error", {}).get("code", "").startswith("cirrussearch"):
            _time.sleep(_random.uniform(3, 6))
            continue
        return data
    log("Wikimedia: hết lượt thử lại.")
    raise requests.ConnectionError("Wikimedia API đang giới hạn (429/bận) — không lưu kết quả rỗng vào cache")


def _wm_candidates(pages, min_w: int) -> list[dict]:
    allowed = [a.lower() for a in load_settings()["footage"]["allowed_licenses"]]
    out = []
    for p in pages:
        title = p.get("title", "")
        if not title.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")):
            continue
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "").lower()
        if not lic or not any(lic.startswith(a) for a in allowed) or " nc" in lic or "-nc" in lic or "nd" in lic.split("-"):
            continue
        if info.get("width", 0) < min_w:
            continue
        artist = re.sub(r"<[^>]+>", "", unescape(meta.get("Artist", {}).get("value", "Unknown"))).strip()
        desc = re.sub(r"<[^>]+>", " ", unescape(meta.get("ImageDescription", {}).get("value", "")))
        cats = meta.get("Categories", {}).get("value", "")
        url = info.get("thumburl") or info.get("url")
        if title.lower().endswith((".tif", ".tiff")) and not info.get("thumburl"):
            continue
        out.append({"id": f"wm-{p.get('pageid')}", "kind": "image", "url": url, "source": "wikimedia",
                    "width": info.get("width", 0), "height": info.get("height", 0),
                    "text": f"{title} {desc} {cats}".lower(),
                    "title": title,
                    "credit": f"{artist[:80]} / Wikimedia Commons ({meta.get('LicenseShortName', {}).get('value', '')})",
                    "page": info.get("descriptionurl", ""), "license": lic, "duration": 0})
    return out


_WM_II = {"prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920,
          "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|Categories"}


def wm_lookup(query: str, n: int = 8, min_w: int = 480) -> list[dict]:
    """query = 'File:Name.jpg' | 'Category:Name' | free text (CirrusSearch)."""
    base = {"action": "query", "format": "json", **_WM_II}
    if query.lower().startswith("file:"):
        data = _wm_get({**base, "titles": query})
    elif query.lower().startswith("category:"):
        data = _wm_get({**base, "generator": "categorymembers", "gcmtitle": query, "gcmtype": "file",
                        "gcmlimit": max(n * 2, 20)})
    else:
        data = _wm_get({**base, "generator": "search", "gsrnamespace": 6,
                        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": n * 2})
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    return _wm_candidates(pages, min_w)[:n]


def pixabay_lookup(query: str, n: int = 20) -> list[dict]:
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    shared_pace("pixabay-api", 0.8)
    r = requests.get("https://pixabay.com/api/videos/",
                     params={"key": key, "q": query[:100], "per_page": max(n, 3), "safesearch": "true"},
                     headers=UA, timeout=30)
    if r.status_code != 200:
        return []
    out = []
    for h in r.json().get("hits", []):
        vids = h.get("videos", {})
        pick = vids.get("large") if vids.get("large", {}).get("url") else vids.get("medium")
        if not pick or not pick.get("url"):
            continue
        out.append({"id": f"pixabay-{h['id']}", "kind": "video", "url": pick["url"], "source": "pixabay",
                    "width": pick.get("width", 0), "height": pick.get("height", 0),
                    "text": h.get("tags", "").lower(), "title": h.get("tags", ""),
                    "credit": f"{h.get('user', 'Pixabay')} / Pixabay", "page": h.get("pageURL", ""),
                    "license": "Pixabay Content License", "duration": h.get("duration", 0)})
    return out


def pexels_lookup(query: str, n: int = 15) -> list[dict]:
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    r = requests.get("https://api.pexels.com/videos/search", params={"query": query, "per_page": n},
                     headers={"Authorization": key, **UA}, timeout=30)
    if r.status_code != 200:
        return []
    out = []
    for v in r.json().get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("width") and f.get("file_type") == "video/mp4"]
        if not files:
            continue
        best = min(files, key=lambda f: abs(max(f["width"], f["height"]) - 1920))
        slug = v.get("url", "").rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
        out.append({"id": f"pexels-{v['id']}", "kind": "video", "url": best["link"], "source": "pexels",
                    "width": best["width"], "height": best["height"], "text": slug.lower(), "title": slug,
                    "credit": f"{v.get('user', {}).get('name', 'Pexels')} / Pexels",
                    "page": v.get("url", ""), "license": "Pexels License", "duration": v.get("duration", 0)})
    return out


_last_call: dict[str, float] = {}


def _pace(host: str, gap: float = 2.5) -> None:
    """At most one request every `gap` seconds per host (Met, Openverse)."""
    wait = _last_call.get(host, 0) + gap - _time.time()
    if wait > 0:
        _time.sleep(wait)
    _last_call[host] = _time.time()


def met_lookup(query: str, n: int = 6) -> list[dict]:
    """Metropolitan Museum Open Access: public-domain (CC0) objects with an image."""
    _pace("met")
    r = requests.get("https://collectionapi.metmuseum.org/public/collection/v1/search",
                     params={"hasImages": "true", "q": query}, headers=UA, timeout=(10, 30))
    r.raise_for_status()
    out = []
    for oid in (r.json().get("objectIDs") or [])[:20]:
        if len(out) >= n:
            break
        _pace("met")
        o = requests.get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}",
                         headers=UA, timeout=(10, 30))
        if o.status_code != 200:
            continue
        o = o.json()
        if not o.get("isPublicDomain") or not o.get("primaryImage"):
            continue
        text = " ".join(str(o.get(k, "")) for k in ("title", "objectName", "culture", "period", "dynasty",
                                                     "department", "medium", "creditLine")).lower()
        text += " " + " ".join(t.get("term", "") for t in (o.get("tags") or [])).lower()
        out.append({"id": f"met-{oid}", "kind": "image", "url": o["primaryImage"], "source": "met",
                    "width": 0, "height": 0, "text": text, "title": o.get("title", ""),
                    "credit": f"{o.get('title', '')[:60]} / The Metropolitan Museum of Art (CC0)",
                    "page": o.get("objectURL", ""), "license": "cc0", "duration": 0})
    return out


def openverse_lookup(query: str, n: int = 8) -> list[dict]:
    """Openverse images that allow commercial use and modification; NC/ND dropped; Wikimedia-hosted skipped."""
    _pace("openverse")
    r = requests.get("https://api.openverse.org/v1/images/",
                     params={"q": query, "license_type": "commercial,modification", "page_size": 20},
                     headers=UA, timeout=(10, 30))
    r.raise_for_status()
    out = []
    for it in r.json().get("results", []):
        lic = (it.get("license") or "").lower()
        if "nc" in lic or "nd" in lic or (it.get("source") or "").lower().startswith("wikimedia"):
            continue
        if "wikimedia.org" in (it.get("url") or ""):
            continue
        if (it.get("width") or 9999) < 800:
            continue
        tags = " ".join(t.get("name", "") for t in (it.get("tags") or []))
        out.append({"id": f"ov-{it['id']}", "kind": "image", "url": it["url"], "source": "openverse",
                    "width": it.get("width") or 0, "height": it.get("height") or 0,
                    "text": f"{it.get('title', '')} {tags}".lower(), "title": it.get("title", ""),
                    "credit": f"{(it.get('creator') or 'Unknown')[:60]} / {it.get('provider', '')} "
                              f"(CC {lic.upper()} {it.get('license_version', '')})".strip(),
                    "page": it.get("foreign_landing_url", ""), "license": lic, "duration": 0})
        if len(out) >= n:
            break
    return out


def _raw_cached(provider: str, query: str) -> list[dict]:
    if provider == "kho":  # local library changes as clips arrive: never cache
        return kho_lookup(query)
    cache = _cache_dir() / "search-beats" / (hashlib.sha1(f"{provider}|{query}".encode()).hexdigest()[:16] + ".json")
    hit = read_json(cache)
    if hit is not None:
        return hit
    try:
        res = {"wikimedia": wm_lookup, "pixabay": pixabay_lookup, "pexels": pexels_lookup,
               "met": met_lookup, "openverse": openverse_lookup, "wmvideo": wmvideo_lookup, "kho": kho_lookup}[provider](query)
    except requests.RequestException as e:
        log(f"{provider} lỗi: {e}")
        return []
    write_json(cache, res)
    return res


def tag_filter(country: str) -> dict:
    """Per-country stock-footage filter from settings.yaml > footage.tag_filters."""
    filters = load_settings()["footage"].get("tag_filters", {})
    f = filters.get(country) or filters.get(country.lower()) or {}
    return {"require_any": [w.lower() for w in f.get("require_any", [])],
            "exclude": [w.lower() for w in f.get("exclude", []) + filters.get("_global_exclude", [])]}


def _has(text: str, word: str) -> bool:
    return re.search(r"(?<![a-z])" + re.escape(word.lower()), text) is not None


def matches(cand: dict, match_terms: list[str], flt: dict) -> bool:
    """Strict subject rule: the asset's title/tags must name the beat's subject; never an excluded place."""
    text = cand.get("text", "")
    if any(_has(text, x) for x in flt.get("exclude", [])):
        return False
    if cand["source"] in ("pixabay", "pexels") and flt.get("require_any"):
        if not any(_has(text, w) for w in flt["require_any"]):
            return False
    if cand.get("pinned"):  # a file the script named explicitly: its subject was chosen by hand
        return True
    return not match_terms or any(_has(text, m) for m in match_terms)


def default_match(query: str) -> list[str]:
    if query.lower().startswith(("file:", "category:")):
        return []
    words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]+", query) if w.lower() not in _GENERIC]
    return words


def beat_candidates(item: dict, flt: dict) -> list[dict]:
    """item: {query, source: wikimedia|pixabay|pexels|any, match?: [...]} → filtered candidates."""
    q = item["query"].strip()
    src = item.get("source", "any")
    if q.lower().startswith(("file:", "category:")):
        src = "wmvideo" if q.lower().endswith((".webm", ".ogv", ".ogg", ".mpg", ".mpeg")) else "wikimedia"
    order = {"any": ["pixabay", "pexels", "wikimedia"], "stock": ["pixabay", "pexels"]}.get(src, [src])
    match_terms = [m.lower() for m in (item.get("match") or default_match(q))]
    flt = {**flt, "exclude": flt.get("exclude", []) + [x.lower() for x in item.get("exclude") or []]}
    out = []
    for prov in order:
        if prov not in PROVIDERS and prov not in ("wikimedia", "met", "openverse", "wmvideo", "kho"):
            continue
        for c in _raw_cached(prov, q):
            if q.lower().startswith("file:"):
                c = {**c, "pinned": True}
            if matches(c, match_terms, flt):
                out.append(c)
    for alt in item.get("alt") or []:  # fallback sources (Met CC0, Openverse) when the named file is unavailable
        out += [c for c in beat_candidates({"exclude": item.get("exclude"), **alt}, flt)
                if not any(c["id"] == o["id"] for o in out)]
    return out


def _wm_standard_thumb(url: str, width: int, size: int = WM_THUMB) -> str:
    """Wikimedia asks bots for standard thumbnail sizes (e.g. 1920 px) instead of originals/odd sizes."""
    from urllib.parse import urlsplit
    u = urlsplit(url)._replace(query="").geturl()
    if "/thumb/" in u:
        return re.sub(r"/(lossy-page1-)?\d+px-", lambda m: f"/{m.group(1) or ''}{size}px-", u)
    if width > size and "/wikipedia/commons/" in u:
        head, name = u.rsplit("/", 1)
        thumb = head.replace("/wikipedia/commons/", "/wikipedia/commons/thumb/") + f"/{name}/{size}px-{name}"
        if name.lower().endswith((".tif", ".tiff")):
            thumb = thumb.replace(f"/{size}px-", f"/lossless-page1-{size}px-") + ".png"
        return thumb
    return u


def _wm_cached(url: str, width: int, suffix: str) -> Path | None:
    """An already-downloaded copy: original, the 1920 px thumbnail, or an older 1280 px one."""
    for u in (url, _wm_standard_thumb(url, width, WM_THUMB), _wm_standard_thumb(url, width, 1280)):
        p = _cache_dir() / (hashlib.sha1(u.encode()).hexdigest()[:20] + suffix)
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


def download_asset(cand: dict) -> dict | None:
    if cand.get("source") == "kho":
        return cand if Path(cand["path"]).exists() else None
    if cand.get("source") == "wmvideo":
        if os.environ.get("STUDIO_CACHED_ONLY") == "1" and not (_cache_dir() / "wmvideo" / f"{cand['id']}.mp4").exists():
            return None
        path = download_wmvideo(cand)
        return {**cand, "path": str(path), "duration": media_duration_safe(path)} if path else None
    suffix = ".mp4" if cand["kind"] == "video" else ".jpg"
    url = cand["url"]
    if cand["kind"] == "image" and url.lower().split("?")[0].endswith(".png"):
        suffix = ".png"
    if cand.get("source") == "wikimedia":
        hit = _wm_cached(url, cand.get("width", 0), suffix)
        if hit:
            return {**cand, "path": str(hit)}
        if os.environ.get("STUDIO_CACHED_ONLY") == "1":  # render only from what is already downloaded
            return None
        url = _wm_standard_thumb(url, cand.get("width", 0))
        if url.endswith(".png") and suffix != ".png":
            suffix = ".png"
    path = _download(url, suffix)
    if not path:
        return None
    return {**cand, "path": str(path)}


# ----------------------------------------------------------------------------- Wikimedia Commons VIDEO (real footage)

def wmvideo_lookup(query: str, n: int = 10, min_w: int = 960) -> list[dict]:
    """Real video clips from Commons (CC0 / PD / CC BY / CC BY-SA). Two steps: list=search, then videoinfo by title
    (generator=search + videoinfo is often refused as 'search too busy')."""
    if query.lower().startswith("file:"):
        titles = [query]
    else:
        data = _wm_get({"action": "query", "format": "json", "list": "search", "srnamespace": 6,
                        "srsearch": f"{query} filetype:video", "srlimit": n * 2})
        titles = [s["title"] for s in data.get("query", {}).get("search", [])]
    if not titles:
        return []
    data = _wm_get({"action": "query", "format": "json", "titles": "|".join(titles[:20]), "prop": "videoinfo",
                    "viprop": "url|size|mediatype|extmetadata",
                    "viextmetadatafilter": "LicenseShortName|Artist|ImageDescription|Categories"})
    allowed = [a.lower() for a in load_settings()["footage"]["allowed_licenses"]]
    out = []
    order = {t: i for i, t in enumerate(titles)}
    for p in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: order.get(p.get("title"), 99)):
        info = (p.get("videoinfo") or [{}])[0]
        if info.get("mediatype") != "VIDEO" or (info.get("width") or 0) < min_w:
            continue
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "").lower()
        if not lic or not any(lic.startswith(a) for a in allowed) or " nc" in lic or "-nc" in lic or "nd" in lic.split("-"):
            continue
        dur = float(info.get("duration") or 0)
        if dur < 4:
            continue
        artist = re.sub(r"<[^>]+>", "", unescape(meta.get("Artist", {}).get("value", "Unknown"))).strip()
        desc = re.sub(r"<[^>]+>", " ", unescape(meta.get("ImageDescription", {}).get("value", "")))
        cats = meta.get("Categories", {}).get("value", "")
        title = p.get("title", "")
        out.append({"id": f"wmv-{p.get('pageid')}", "kind": "video", "url": info.get("url"), "source": "wmvideo",
                    "width": info.get("width", 0), "height": info.get("height", 0), "duration": dur,
                    "text": f"{title} {desc} {cats}".lower(), "title": title,
                    "credit": f"{artist[:80]} / Wikimedia Commons ({meta.get('LicenseShortName', {}).get('value', '')})",
                    "page": info.get("descriptionurl", ""), "license": lic})
        if len(out) >= n:
            break
    return out


def download_wmvideo(cand: dict, seconds: float = 0.0) -> Path | None:
    """Cut a window of a (possibly huge) Commons video straight from the server with HTTP range seeks,
    re-encoded to 1080p H.264 without audio. Cached by page id."""
    import subprocess
    out = _cache_dir() / "wmvideo" / f"{cand['id']}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and out.stat().st_size > 50_000:
        return out
    dur = float(cand.get("duration") or 0)
    seconds = seconds or (240.0 if dur > 300 else 60.0)  # long walks: a 4-minute window gives many distinct shots
    start = min(max(0.0, dur * 0.15), max(0.0, dur - seconds)) if dur > seconds else 0.0
    take = min(seconds, dur) if dur else seconds
    part = out.with_name(f"{out.stem}.{os.getpid()}.part.mp4")
    for attempt in range(3):
        _wm_pace()
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-rw_timeout", "60000000", "-user_agent", UA["User-Agent"], "-ss", f"{start:.1f}",
                            "-i", cand["url"], "-t", f"{take:.1f}", "-an",
                            "-vf", "scale='min(1920,iw)':-2,fps=30", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "20", "-pix_fmt", "yuv420p", str(part)], capture_output=True, text=True)
        if r.returncode == 0 and part.exists() and part.stat().st_size > 50_000:
            part.replace(out)  # only a finished file ever gets the cache name (a killed run left broken mp4s)
            return out
        part.unlink(missing_ok=True)
        log(f"Tải video Commons lỗi ({cand['title'][:50]}): {r.stderr[-160:]}")
        if "429" in r.stderr and os.environ.get("STUDIO_WM_FAST") == "1" and not cand.get("pinned"):
            break  # a file named in the approved shot list is worth waiting for; search results are not
        # Wikimedia asks for Retry-After 600 s when it throttles: wait it out for files we really need
        _time.sleep(610 if "429" in r.stderr else 20 * (attempt + 1))
    out.unlink(missing_ok=True)
    return None


def media_duration_safe(path) -> float:
    from .common import media_duration
    try:
        return float(media_duration(Path(path)) or 0)
    except Exception:  # noqa: BLE001
        return 0.0


# ----------------------------------------------------------------------------- local clip library (kho-clip)

def kho_lookup(query: str, n: int = 12) -> list[dict]:
    """Licensed clips already on disk: data/kho-clip/<topic>/*.mp4 + credits.json [{file, user, page_url, tags, license}].
    query = '<topic>' or '<topic>:<word word ...>' (words matched against file name + tags)."""
    topic, _, words = query.partition(":")
    local = du_an.home("kho-clip", topic.strip())  # local mirror: NAS reads time out
    folder = local if local.exists() else path_of("data") / "kho-clip" / topic.strip()
    if not folder.exists():
        return []
    credits = {c["file"]: c for c in (read_json(folder / "credits.json") or [])}
    want = [w.lower() for w in words.split() if w]
    out = []
    for f in sorted(folder.glob("*")):
        try:  # the library lives on the NAS: a file that times out is skipped, not fatal
            if f.suffix.lower() not in (".mp4", ".mov", ".webm", ".m4v") or f.stat().st_size < 50_000:
                continue
        except OSError:
            continue
        c = credits.get(f.name, {})
        text = f"{f.stem} {c.get('tags', '')}".lower().replace("-", " ").replace("_", " ")
        if want and not any(w in text for w in want):
            continue
        out.append({"id": f"kho-{topic}-{f.stem}", "kind": "video", "url": str(f), "path": str(f), "source": "kho",
                    "width": 1920, "height": 1080, "duration": media_duration_safe(f), "text": text,
                    "title": c.get("title") or f.stem,
                    "credit": f"{c.get('user', 'Unknown')} / {c.get('site', 'Pixabay')} ({c.get('license', 'Pixabay License')})",
                    "page": c.get("page_url", ""), "license": c.get("license", "pixabay")})
    # people first, then by name; spread picks with a stable shuffle on the query
    import random as _r
    _r.Random(query).shuffle(out)
    return out[:n]
