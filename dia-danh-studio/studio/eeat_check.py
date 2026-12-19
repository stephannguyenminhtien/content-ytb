"""Rule-based quality gate for E-E-A-T and NLP requirements (no AI cost)."""
from __future__ import annotations

import re

from .common import load_settings

FAKE_EXPERIENCE = {
    "vi": [r"\btôi đã (đến|tới|đi|đứng)", r"\bkhi tôi (đến|tới|đứng|ở)", r"\bchuyến đi của tôi"],
    "en": [r"\bI (visited|went|stood|traveled|travelled)\b", r"\bwhen I was there\b", r"\bmy trip\b"],
    "ja": [r"私が訪れ", r"私は(行|訪)", r"僕が(行|訪)"],
}


def length_of(text: str, unit: str) -> int:
    if unit == "chars":
        return len(re.sub(r"\s", "", text))
    return len(text.split())


def check(script: dict, channel: dict, market_id: str, research_data: dict) -> dict:
    settings = load_settings()
    market = settings["markets"][market_id]
    unit = market["unit"]
    issues, warnings = [], []
    narr = "\n".join(s["narration"] for s in script["segments"])

    # Length
    lo = channel.get("long_minutes", [8, 15])[0] * market["speed_per_min"]
    hi = channel.get("long_minutes", [8, 15])[1] * market["speed_per_min"]
    n = length_of(narr, unit)
    if n < lo * 0.75:
        issues.append(f"Lời dẫn quá ngắn: {n} (cần ≥ {lo})")
    elif n > hi * 1.25:
        warnings.append(f"Lời dẫn dài: {n} (mục tiêu ≤ {hi})")

    # Hook ≤ ~15s
    hook = script["segments"][0]["narration"] if script["segments"] else ""
    hook_max = market["speed_per_min"] * 20 / 60
    if length_of(hook, unit) > hook_max:
        warnings.append(f"Hook dài hơn ~20 giây ({length_of(hook, unit)})")

    # Fake first-hand experience
    for pat in FAKE_EXPERIENCE.get(market_id, []):
        if re.search(pat, narr, flags=re.IGNORECASE):
            issues.append(f"Có câu bịa trải nghiệm cá nhân (mẫu: {pat})")

    # Facts must be traceable to research notes / cited sources
    known = research_data.get("notes", "") + " ".join(s["url"] for s in research_data.get("sources", []))
    facts = script.get("facts", [])
    if len(facts) < 5:
        issues.append(f"Quá ít dữ kiện có nguồn: {len(facts)} (cần ≥ 5)")
    untraced = [f for f in facts if not f["source_url"] or f["source_url"].split("#")[0] not in known]
    if untraced:
        issues.append(f"{len(untraced)} dữ kiện có nguồn không nằm trong ghi chú nghiên cứu")
    wiki_only = facts and all("wikipedia.org" in f["source_url"] for f in facts)
    if wiki_only:
        # anh 19/12/2026: ngoại lệ ghi trong config/settings.yaml → kiem_tra.nguon_toan_wikipedia
        if (settings.get("kiem_tra") or {}).get("nguon_toan_wikipedia", "chan") == "canh_bao":
            warnings.append("Toàn bộ nguồn là Wikipedia (ngoại lệ anh 19/12: chỉ cảnh báo, không chặn)")
        else:
            issues.append("Toàn bộ nguồn là Wikipedia")

    # NLP techniques
    used = {t.strip() for s in script["segments"] for t in s.get("nlp_techniques", [])}
    missing = [t for t in channel.get("nlp_focus", []) if t not in used]
    if len(used) < 4:
        warnings.append(f"Mới dùng {len(used)} kỹ thuật NLP (cần ≥ 4)")
    if missing:
        warnings.append(f"Thiếu kỹ thuật NLP bắt buộc: {missing}")

    # Packaging
    title_max = 40 if market_id == "ja" else 70
    if len(script["title"]) > title_max:
        warnings.append(f"Tiêu đề dài {len(script['title'])} ký tự (≤ {title_max})")
    thumb = script["thumbnail_text"]
    if (market_id == "ja" and len(thumb) > 12) or (market_id != "ja" and len(thumb.split()) > 5):
        warnings.append("Chữ thumbnail quá dài")
    if script.get("open_questions"):
        warnings.append(f"{len(script['open_questions'])} câu hỏi mở cần người xem lại")

    return {"status": "FAIL" if issues else ("REVIEW" if warnings else "OK"),
            "issues": issues, "warnings": warnings, "narration_length": n, "unit": unit,
            "nlp_used": sorted(used)}
