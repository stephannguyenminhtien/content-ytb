#!/usr/bin/env python3
"""hookscore.py - score a YouTube hook before you waste a take on it.

Five properties, 0-100 each, and a verdict that is 60% the mean and 40% the weakest one. The
weakest-link weighting is deliberate: a hook with four strong properties and one dead one is a hook
that leaks at the dead one, and averaging hides that.

    python3 hookscore.py hooks.txt            # one hook per line, ranked
    python3 hookscore.py --hook "one line"    # score a single hook
    python3 hookscore.py --json hooks.txt     # machine-readable

WHAT THIS CAN AND CANNOT TELL YOU. Measured against 74 real short-form hooks (first 15 seconds of
auto-captions, top-8 and bottom-8 by views across five channels): it separates deliberately bad
hooks from real ones well, and it separates a creator's own hits from their own misses barely at
all. Treat a low score as a reason to look again, never a high score as a promise.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FORMULAS = json.load(open(os.path.join(HERE, "hooks.json"), encoding="utf-8"))["hooks"]

FILLER = {"basically","actually","literally","just","really","very","so","kind","sort","like",
          "guys","hey","welcome","today","video","subscribe","channel"}
VAGUE = {"amazing","incredible","insane","crazy","huge","massive","game","changer","secret",
         "powerful","ultimate","best","revolutionary","mind","blowing","unbelievable"}
CONCRETE = re.compile(r"\b(\d[\d,.]*\s?(%|k|m|x|s|m|h)?|\$\d|\d+\s?(second|minute|hour|day|week|month|year)s?)\b", re.I)
YOU = re.compile(r"\b(you|your|you're|youre|yourself)\b", re.I)
STAKE = re.compile(r"\b(lose|lost|wasting|waste|quit|fail|broke|cost|risk|before|stop|never|die|dying|dead)\b", re.I)
CURIOSITY = re.compile(r"\b(why|how|what|which|until|before|but|nobody|almost|except|reason|actually)\b", re.I)

def words(t): return re.findall(r"[\w'%$.]+", t.lower())

# --- Bản Việt hóa cho 10 kênh Địa Danh: từ khóa tiếng Việt chạy song song với tiếng Anh ---
# (Tiếng Nhật chưa có bộ từ khóa: hook bản ja chỉ chấm được BREVITY/cấu trúc, hãy đọc to để duyệt.)
VI_CHARS = re.compile(r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)
def is_vi(t): return bool(VI_CHARS.search(t))
VI_FILLER = re.compile(r"\b(xin chào|chào mừng|hôm nay|các bạn ơi|thì là|kiểu như|nói chung|đăng ký kênh|đăng ký|kênh|video|nhé|nha)\b", re.I)
VI_VAGUE = re.compile(r"\b(tuyệt vời|siêu|đỉnh cao|đỉnh|cực kỳ|cực|kinh khủng|bí mật|hoàn hảo|tốt nhất|đẹp nhất|không thể tin|sốc|xịn sò|thần thánh)\b", re.I)
VI_CONCRETE = re.compile(r"\b\d[\d,.]*\s?(%|k|đ|nghìn|ngàn|triệu|cm|giây|phút|giờ|tiếng|ngày|tuần|tháng|năm|lần|mét|m|km|độ|tầng|tấn|tỷ|thế kỷ)?\b", re.I)
VI_YOU = re.compile(r"\b(bạn|các bạn|anh em|anh chị|anh/chị|anh chị em|quý anh|chị em|chính bạn)\b", re.I)
VI_STAKE = re.compile(r"\b(mất|tốn|phí|lỗ|sai|hỏng|lỗi|đừng|trước khi|dừng|thất bại|lãng phí|rủi ro|sụp đổ|sụp|biến mất|bỏ hoang|chôn vùi|nguy hiểm|chết|cấm|phạt|bị lừa|tàn phá)\b", re.I)
VI_CURIOSITY = re.compile(r"\b(tại sao|vì sao|như thế nào|thế nào|cách nào|cái gì|điều gì|cho đến khi|nhưng|không ai|ít ai|hầu hết|trừ khi|lý do|thật ra|thực ra|hóa ra|bí quyết|bí ẩn|bằng cách nào|ra sao|chưa ai)\b", re.I)
VI_CLOSED = re.compile(r"\b(bởi vì|vì vậy|nghĩa là|do đó)\b", re.I)

def specificity(t):
    w = words(t)
    if not w: return 0
    nums = len(CONCRETE.findall(t))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    if is_vi(t):
        nums = max(nums, len(VI_CONCRETE.findall(t)))
        vague += len(VI_VAGUE.findall(t))
        filler += len(VI_FILLER.findall(t))
    s = 34 + nums * 22 - vague * 16 - filler * 5
    # proper nouns that are not sentence-initial read as named things
    if not is_vi(t):  # tiếng Việt viết hoa tên riêng ít, bỏ phần cộng này
        s += min(18, 6 * sum(1 for x in t.split()[1:] if x[:1].isupper()))
    return max(0, min(100, s))

def address(t):
    n = len(YOU.findall(t)) + len(VI_YOU.findall(t))
    head = " ".join(t.split()[:8 if is_vi(t) else 6])
    first = 30 if (YOU.search(head) or VI_YOU.search(head)) else 0
    return max(0, min(100, 26 + n * 20 + first))

def stakes(t):
    n = len(STAKE.findall(t)) + len(VI_STAKE.findall(t))
    conc = CONCRETE.search(t) or (is_vi(t) and re.search(r"\d", t))
    return max(0, min(100, 22 + n * 26 + (14 if conc else 0)))

def curiosity(t):
    n = len(CURIOSITY.findall(t)) + len(VI_CURIOSITY.findall(t))
    q = 18 if t.strip().endswith("?") else 0
    # a hook that resolves itself has no gap left
    closed = -18 if (re.search(r"\b(because|so that|which means)\b", t, re.I) or VI_CLOSED.search(t)) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))

def brevity(t):
    n = len(words(t))
    if n == 0: return 0
    if is_vi(t):
        # tiếng Việt đếm theo âm tiết: ~180-200 âm tiết/phút, 10 giây ~ 12-32 âm tiết
        if 12 <= n <= 32: return 100
        if n < 12: return max(30, 100 - (12 - n) * 9)
        return max(10, 100 - (n - 32) * 6)
    # 9-24 words is the band a spoken hook lands in at ~150wpm inside 10 seconds
    if 9 <= n <= 24: return 100
    if n < 9:  return max(30, 100 - (9 - n) * 11)
    return max(10, 100 - (n - 24) * 7)

PROPS = [("SPECIFICITY", specificity), ("ADDRESS", address), ("STAKES", stakes),
         ("CURIOSITY", curiosity), ("BREVITY", brevity)]

def classify(t):
    best, hits = None, 0
    for f in FORMULAS:
        n = sum(1 for p in f["match"] + f.get("match_vi", []) if re.search(p, t, re.I))
        if n > hits: best, hits = f, n
    return (best["name"] if best else "Unclassified"), hits

def score(t):
    parts = {n: fn(t) for n, fn in PROPS}
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    name, hits = classify(t)
    return parts, verdict, name, hits

def band(v): return "STRONG" if v >= 72 else "WORKABLE" if v >= 55 else "WEAK"

def report(t, parts, verdict, name, hits):
    print(f"\n  {t.strip()}")
    print(f"  {'-' * min(72, max(20, len(t.strip())))}")
    for k, v in parts.items():
        print(f"    {k:<12} {v:3d}  {'#' * (v // 5)}")
    print(f"    {'VERDICT':<12} {verdict:3d}  {band(verdict)}")
    print(f"    formula      {name}" + (f"  ({hits} pattern{'s' if hits != 1 else ''} matched)" if hits else "  (no formula matched - that is usually a summary, not a hook)"))
    low = min(parts, key=parts.get)
    print(f"    weakest      {low} - {(FIX_VI if is_vi(t) else FIX)[low]}")

FIX_VI = {
 "SPECIFICITY": "đổi một tính từ thành con số, tên riêng hoặc mốc thời gian",
 "ADDRESS": "gọi 'bạn' trong 8 chữ đầu",
 "STAKES": "nói rõ điều gì đã mất/đang mất, hoặc người xem bỏ lỡ gì nếu không biết",
 "CURIOSITY": "cắt nửa câu đã tự trả lời",
 "BREVITY": "12-32 âm tiết. Đọc to, hết hơi thì dừng",
}

FIX = {
 "SPECIFICITY": "swap one adjective for a number, a name or a date",
 "ADDRESS": "say 'you' in the first six words",
 "STAKES": "name what it costs them to keep doing it the current way",
 "CURIOSITY": "cut the half of the sentence that answers itself",
 "BREVITY": "9 to 24 words. Read it out loud and stop where you run out of breath",
}

def main():
    try: sys.stdout.reconfigure(encoding="utf-8")  # tiếng Việt/Nhật trên console Windows
    except Exception: pass
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if "--hook" in a:
        lines = [a[a.index("--hook") + 1]]
    elif a and os.path.exists(a[0]):
        lines = [l for l in open(a[0], encoding="utf-8").read().splitlines() if l.strip()]
    else:
        print(__doc__); sys.exit(1 if not a else 0)
    out = []
    for t in lines:
        parts, verdict, name, hits = score(t)
        out.append({"hook": t.strip(), "properties": parts, "verdict": verdict,
                    "band": band(verdict), "formula": name, "matched": hits})
    out.sort(key=lambda r: -r["verdict"])
    if as_json:
        print(json.dumps([{k: v for k, v in r.items() if k != "matched"} for r in out], indent=1)); return
    for r in out:
        report(r["hook"], r["properties"], r["verdict"], r["formula"], r["matched"])
    if len(out) > 1:
        print(f"\n  winner: {out[0]['hook'].strip()}  ({out[0]['verdict']}, {out[0]['band']})\n")

if __name__ == "__main__":
    main()
