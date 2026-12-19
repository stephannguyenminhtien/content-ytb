"""Kiểm thử bản Việt hóa (viết TRƯỚC khi sửa mã). Chạy: python3 -I tests/test_viet.py"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "skills")
if not os.path.isdir(S):  # bản cài: ~/.claude/youtube/tests -> ~/.claude/skills
    S = os.path.join(os.path.dirname(ROOT), "skills")
if not os.path.isdir(S):  # trong repo: van-hanh-youtube/youtube-agent-skill -> <repo>/.claude/skills
    S = os.path.join(os.path.dirname(os.path.dirname(ROOT)), ".claude", "skills")
sys.path[:0] = [os.path.join(S, d) for d in ("yt-script", "yt-package", "yt-edit", "yt-chapters")]
import hookscore, title, deadair  # noqa

try: sys.stdout.reconfigure(encoding="utf-8")  # console Windows (python -I bỏ qua PYTHONIOENCODING)
except Exception: pass

fails = []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + (f"  [{info}]" if info else ""))
    if not cond: fails.append(name)

# --- hookscore ---
good = "Bạn đang nghĩ Kim tự tháp Giza do nô lệ xây, 3 phát hiện khảo cổ này sẽ cho bạn biết vì sao"
bad = "Xin chào các bạn, hôm nay mình sẽ giới thiệu một địa danh siêu đẹp tuyệt vời"
pg, vg, fg, _ = hookscore.score(good)
pb, vb, fb, _ = hookscore.score(bad)
check("hook VN tốt > hook VN dở", vg > vb + 10, f"{vg} vs {vb}")
check("hook VN tốt có ADDRESS (bạn)", pg["ADDRESS"] >= 60, pg["ADDRESS"])
check("hook VN tốt có SPECIFICITY (số 3)", pg["SPECIFICITY"] >= 50, pg["SPECIFICITY"])
check("hook VN dở bị trừ SPECIFICITY (siêu, tuyệt vời, hôm nay)", pb["SPECIFICITY"] < 40, pb["SPECIFICITY"])
check("hook VN nhận công thức", fg != "Unclassified", fg)
check("câu hỏi VN nhận The Question", hookscore.classify("Tại sao Pompeii bị chôn vùi sau 2 ngày?")[0] == "The Question")
check("hook gọi anh/chị có ADDRESS", hookscore.address("Anh/chị đứng trước tháp Eiffel thường bỏ qua 2 chi tiết này") >= 60)
check("hook tiếng Anh vẫn chạy", hookscore.score("You are wasting 30 seconds of every video and here is why")[1] > 40)
check("brevity VN 20 âm tiết = 100", hookscore.brevity("một hai ba bốn năm sáu bảy tám chín mười một hai ba bốn năm sáu bảy tám chín mười") == 100)

# --- title ---
r = title.check("Địa danh tuyệt vời nhất cho người mê du lịch", "ĐỊA DANH DU LỊCH")
kinds = [k for k, _ in r["issues"]]
check("title VN bắt từ mơ hồ", "vague" in kinds, kinds)
check("title VN bắt trùng chữ với thumbnail", "duplicate" in kinds, kinds)
r2 = title.check("Vì sao Petra bị bỏ hoang sau 600 năm thịnh vượng?", "THÀNH PHỐ ĐÁ HỒNG")
k2 = [k for k, _ in r2["issues"]]
check("title VN tốt không bị trùng", "duplicate" not in k2, k2)
check("title VN tốt điểm cao hơn", r2["score"] > r["score"], f'{r2["score"]} vs {r["score"]}')

# --- deadair ---
srt = """1
00:00:00,000 --> 00:00:02,000
Ờ thì

2
00:00:02,100 --> 00:00:05,000
Hôm nay mình nói về kim tự tháp Giza

3
00:00:07,000 --> 00:00:08,000
Ừm

4
00:00:08,100 --> 00:00:11,000
Hôm nay mình nói về kim tự tháp cho rõ
"""
p = os.path.join(tempfile.mkdtemp(), "t.srt"); open(p, "w", encoding="utf-8").write(srt)
out = subprocess.run([sys.executable, "-I", os.path.join(S, "yt-edit", "deadair.py"), p, "--json"],
                     capture_output=True, text=True)
d = json.loads(out.stdout) if out.returncode == 0 else {"cuts": []}
kinds = [c["kind"] for c in d["cuts"]]
check("deadair bắt từ đệm VN (Ờ thì, Ừm)", kinds.count("FILLER") == 2, kinds)
check("deadair bắt nói lại câu VN", "REPEAT" in kinds, kinds)
check("deadair bắt khoảng lặng", "DEAD" in kinds, kinds)

# --- chapters (từ khóa VN) ---
import chapters
kw = chapters.keywords("Đá vôi Tura phủ ngoài kim tự tháp, khối đá vôi được kéo bằng thuyền")
check("chapters lấy được từ khóa VN", "đá vôi" in kw and "kim tự" in kw, kw)

print(f"\n{len(fails)} lỗi")
sys.exit(1 if fails else 0)
