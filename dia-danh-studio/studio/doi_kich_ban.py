"""Đội tìm thông tin + đội chấm điểm cho đội viết (anh 17/12): chạy bằng mô hình trên máy khi AI_LOCAL=1.

  fact_sheet(topic, notes)          -> bảng dữ kiện "FACT | SOURCE_URL" rút từ nguồn miễn phí (đội tìm thông tin),
                                       để mô hình nhỏ viết từ bảng gọn thay vì đọc 60.000 ký tự thô.
  cham_diem(d, topic, sources, ...) -> chấm 10 mục của van-hanh-youtube/bo-chuan-chat-luong.md, mục 2:
                                       đạt khi >= 9/10 và đủ 4 mục bắt buộc (1, 2, 3, 7). Mục nào trượt có
                                       lời nhắc tiếng Anh để vòng sau viết lại.
Phần đo được (độ dài, câu ngắn, số có nguồn, móc lại, kết) chấm bằng máy; phần cần đọc hiểu (lý do xem, móc
5 giây, lời hứa 30 giây, kết) do mô hình chấm VÀ máy chấm cùng phải đạt, vì mô hình nhỏ hay chấm dễ.
"""
from __future__ import annotations

import re

from . import ai_gemini

GREET = re.compile(r"^(hi|hello|hey|welcome|in this video|today we|today,? we|what's up|good (morning|evening))\b", re.I)
VAGUE = ("very beautiful", "amazing", "stunning", "breathtaking", "incredible", "must-see", "hidden gem", "truly unique")
NEXT = re.compile(r"\b(next|coming up|but|wait|why|how|what|later|stay|keep watching|here's|find out)\b", re.I)
END_BAD = re.compile(r"thanks? (you )?for watching", re.I)
END_OK = re.compile(r"\b(next (episode|video|week|time)|subscribe|follow|tập sau|in the next)\b", re.I)

FACT_SYS = ("You are the research team of a travel documentary channel. From the SOURCE text, pull out concrete facts a "
            "viewer would not already know: numbers with units, dates, names, prices, rules, visitor tips. Copy every "
            "number exactly as written in the source. Never add anything that is not in the text.")
FACT_SCHEMA = {"type": "object", "properties": {"facts": {"type": "array", "items": {"type": "object", "properties": {
    "claim": {"type": "string"}, "source_url": {"type": "string"}}, "required": ["claim", "source_url"]}}},
    "required": ["facts"]}

JUDGE_SYS = ("You are a strict YouTube script reviewer. Judge only what is written. Answer false when in doubt. "
             "Give a one-sentence reason for each answer.")
ITEM = {"type": "object", "properties": {"pass": {"type": "boolean"}, "reason": {"type": "string"}},
        "required": ["pass", "reason"]}
JUDGE_SCHEMA = {"type": "object", "properties": {"why_watch": ITEM, "hook": ITEM, "promise_30s": ITEM, "ending": ITEM},
                "required": ["why_watch", "hook", "promise_30s", "ending"]}


def fact_sheet(topic: dict, notes: str, per_block: int = 12000, log=print) -> str:
    """One local call per source block (Wikipedia, official site, Wikivoyage). Returns 'FACT | URL' lines."""
    lines: list[str] = []
    for block in re.split(r"\n\n(?=SOURCE: )", notes):
        m = re.match(r"SOURCE: (\S+)\n", block)
        if not m:
            continue
        url, text = m.group(1), block[m.end():]
        for i in range(0, min(len(text), per_block), per_block):  # 1 call per source: ~3 min each on qwen3:8b
            user = (f"Topic: {topic['place']} — {topic['angle']}\nSOURCE URL: {url}\nSOURCE:\n{text[i:i + per_block]}\n\n"
                    f"List 10–15 facts, one short sentence each. Every source_url must be exactly {url}.")
            try:
                res = ai_gemini.ask_json("flash", FACT_SYS, user, FACT_SCHEMA, 2500)
            except Exception as e:  # noqa: BLE001
                log(f"[{topic['id']}] đội tìm thông tin: bỏ qua 1 đoạn của {url} ({str(e)[:80]})")
                continue
            for f in res.get("facts") or []:
                c = (f.get("claim") or "").strip().replace("|", "/")
                if len(c) > 15:
                    lines.append(f"{c} | {url}")
    seen, out = set(), []
    for x in lines:
        k = x.lower()[:80]
        if k not in seen:
            seen.add(k)
            out.append(x)
    log(f"[{topic['id']}] đội tìm thông tin: {len(out)} dữ kiện từ {len(set(x.rsplit('| ', 1)[-1] for x in out))} nguồn")
    return "\n".join(out)


def _beats(d: dict) -> list[dict]:
    return [b for g in d.get("segments", []) for b in g.get("beats", [])]


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def cham_diem(d: dict, topic: dict, number_problems: list[str], judge: bool = True) -> dict:
    """Score a draft on the 10 content items. Returns {diem, dat, muc: {n: {dat, ly_do}}, sua: [feedback lines]}."""
    beats = _beats(d)
    en = [b.get("en", "") for b in beats]
    words = sum(len(x.split()) for x in en)
    muc: dict[int, dict] = {}

    def put(n: int, ok: bool, why: str) -> None:
        muc[n] = {"dat": bool(ok), "ly_do": why}

    first = en[0] if en else ""
    head = " ".join(" ".join(en).split()[:75])  # ~30 seconds at 150 words/minute
    last = " ".join(en[-2:]) if en else ""
    ww = (d.get("why_watch") or "").strip()
    jr = {}
    if judge and beats:
        user = (f"Topic: {topic['place']} — {topic['angle']}\nTITLE: {d.get('title_en', '')}\nWHY_WATCH: {ww}\n"
                f"FIRST LINE (first 5 seconds): {first}\nFIRST 30 SECONDS: {head}\nLAST LINES: {last}\n\n"
                "why_watch: is it one specific sentence saying why a viewer should pick THIS video over others?\n"
                "hook: is the first line a specific surprising fact or an open question (no greeting, no channel intro)?\n"
                "promise_30s: does the first 30 seconds deliver or clearly set up what the title promises?\n"
                "ending: does it end with a payoff (a surprising final fact or answer that closes the question raised in "
                "the first line) followed by a specific next-episode promise (not just 'thanks for watching')?")
        try:
            jr = ai_gemini.ask_json("flash", JUDGE_SYS, user, JUDGE_SCHEMA, 1500)
        except Exception as e:  # noqa: BLE001
            jr = {"_loi": str(e)[:120]}

    def j(key: str) -> tuple[bool, str]:
        x = jr.get(key)
        if not isinstance(x, dict):
            return (not judge or "_loi" in jr), "chưa chấm được bằng mô hình"
        return bool(x.get("pass")), x.get("reason", "")

    ok, why = j("why_watch")
    put(1, ok and 0 < len(ww.split()) <= 40 and len(_sentences(ww)) <= 2, f"why_watch: {why}")
    ok, why = j("hook")
    put(2, ok and not GREET.match(first) and (bool(re.search(r"\d|\?", first)) or len(first.split()) <= 25), f"hook: {why}")
    ok, why = j("promise_30s")
    put(3, ok, f"30s: {why}")
    nf = len(d.get("facts", []))
    put(4, nf >= 12, f"{nf} dữ kiện có nguồn (cần ≥ 12)")
    segs = [g.get("beats", []) for g in d.get("segments", []) if g.get("beats")]
    rh = sum(1 for g in segs[:-1] if g and (g[-1].get("en", "").rstrip().endswith("?") or NEXT.search(g[-1].get("en", ""))))
    need = max(1, round(0.6 * max(0, len(segs) - 1)))
    put(5, rh >= need, f"{rh}/{max(0, len(segs) - 1)} chương có câu móc sang chương sau (cần ≥ {need})")
    spec = sum(1 for x in en if re.search(r"\d", x) or re.search(r"\s[A-Z][a-z]{2,}", x))
    vague = sum(x.lower().count(v) for x in en for v in VAGUE)
    put(6, beats and spec / len(beats) >= 0.6 and vague <= 2,
        f"{spec}/{len(beats)} câu có số hoặc tên riêng (cần ≥ 60%), {vague} từ chung chung (tối đa 2)")
    no_url = [f for f in d.get("facts", []) if not f.get("source_url")]
    put(7, not number_problems and not no_url and nf > 0,
        f"{len(number_problems)} con số không có nguồn, {len(no_url)} dữ kiện thiếu link")
    put(8, 1100 <= words <= 1450, f"{words} từ tiếng Anh (cần 1.100–1.450)")
    sents = [s for x in en for s in _sentences(x)]
    short = sum(1 for s in sents if len(s.split()) <= 20)
    alien = [b.get("vi", "")[:40] for b in beats if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", b.get("vi", ""))]
    put(9, sents and short / len(sents) >= 0.9 and not alien,
        f"{short}/{len(sents)} câu ≤ 20 từ (cần ≥ 90%); {len(alien)} câu tiếng Việt lẫn chữ Hán/Nhật/Hàn {alien[:2]}")
    ok, why = j("ending")
    put(10, ok and not END_BAD.search(last) and bool(END_OK.search(last) or "?" in last), f"kết: {why}")

    diem = sum(1 for v in muc.values() if v["dat"])
    bat_buoc = all(muc[n]["dat"] for n in (1, 2, 3, 7))
    hint = {1: "Rewrite why_watch: ONE specific sentence on why this viewer should pick this video over the others.",
            2: "Beat 1 must open with a specific surprising fact (a number, a name) or an open question. No greeting.",
            3: "Deliver or clearly set up the title's promise within the first 75 words (30 seconds).",
            4: "Use at least 12 different sourced facts (numbers with units, dates, names) from the research notes.",
            5: "End every chapter with a re-hook line (a question or a promise of what comes next).",
            6: "Replace vague words (amazing, stunning, breathtaking) with numbers, names and years.",
            7: "Every number you state must be in a sourced fact; drop the ones you cannot source.",
            8: "Total English narration must be 1,250–1,400 words.",
            9: "Split sentences longer than 20 words. Vietnamese lines must use only Vietnamese (no Chinese/Japanese/Korean characters).",
            10: "End with a payoff that answers the opening hook with a surprising final fact, then a specific "
                "next-episode promise; never 'thanks for watching'."}
    sua = [f"{hint[n]} (now: {muc[n]['ly_do']})" for n in sorted(muc) if not muc[n]["dat"]]
    return {"diem": diem, "dat": diem >= 9 and bat_buoc, "bat_buoc_dat": bat_buoc, "tu": words,
            "muc": muc, "sua": sua}
