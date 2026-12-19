"""Offline end-to-end test: no API keys, no network.

Fakes: script (hand-written), voice (sine tone sized to the text), footage (ffmpeg test clips + one image).
Checks that the real ffmpeg assembly, subtitles (Latin + Japanese), thumbnail, shorts and upload kit work.
Run:  python -m tests.test_offline
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import footage, pipeline, voice  # noqa: E402
from studio.common import get_channel, media_duration  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="studio_test_"))
COLORS = ["testsrc2", "smptebars", "rgbtestsrc", "testsrc", "mandelbrot", "cellauto"]


def fake_clip(i: int) -> Path:
    p = TMP / f"clip{i}.mp4"
    if not p.exists():
        src = COLORS[i % len(COLORS)]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"{src}=size=1280x720:rate=30",
                        "-t", "8", "-c:v", "libx264", "-preset", "ultrafast", str(p)], check=True)
    return p


def fake_image() -> Path:
    p = TMP / "photo.jpg"
    img = Image.new("RGB", (2000, 1300))
    for x in range(0, 2000, 40):
        for y in range(0, 1300, 40):
            img.paste((x % 255, y % 255, 140), (x, y, x + 40, y + 40))
    img.save(p)
    return p


counter = {"n": 0}


def fake_find(shot, landmark, orientation, used):
    counter["n"] += 1
    n = counter["n"]
    if n % 5 == 0:
        return {"id": f"img{n}", "kind": "image", "path": str(fake_image()), "credit": "Tester / Wikimedia Commons (CC BY 4.0)",
                "page": "https://commons.wikimedia.org/wiki/File:Test.jpg", "license": "cc by 4.0",
                "shot_type": shot["shot_type"], "query": shot["query"]}
    return {"id": f"v{n}", "kind": "video", "path": str(fake_clip(n)), "credit": f"Tester {n} / Pexels",
            "page": f"https://www.pexels.com/video/{n}/", "license": "Pexels License",
            "shot_type": shot["shot_type"], "query": shot["query"]}


def fake_tts(text, out, v):
    out.parent.mkdir(parents=True, exist_ok=True)
    secs = max(2.0, len(text) / 15)  # ~15 chars per second
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=220:duration={secs}",
                    str(out)], check=True)
    return media_duration(out)


def shots(q):
    return [{"shot_type": "aerial", "query": f"{q} aerial"}, {"shot_type": "wide", "query": q},
            {"shot_type": "medium", "query": q}, {"shot_type": "close", "query": q}]


SRC = "https://whc.unesco.org/en/list/437"
SCRIPTS = {
    "vi": {
        "title": "Kim tự tháp Giza được xây thế nào?",
        "title_alternatives": ["Bí mật kỹ thuật của Kim tự tháp Giza"],
        "thumbnail_text": "2,3 TRIỆU KHỐI ĐÁ",
        "description_intro": "Kim tự tháp Giza được xây bằng cách nào khi chưa có máy móc? Video đi qua từng bài toán kỹ thuật.",
        "tags": ["kim tự tháp giza", "great pyramid of giza", "ai cập"],
        "main_entity": "Great Pyramid of Giza", "related_entities": ["Khufu", "Ai Cập"],
        "segments": [
            {"heading": "Mở đầu", "narration": "Hai triệu ba trăm nghìn khối đá. Không có cần cẩu. Vậy họ đã làm thế nào?",
             "shots": shots("pyramid"), "nlp_techniques": ["open_loops", "contrast_frames"]},
            {"heading": "Bài toán vật liệu", "narration": "Hãy hình dung bạn đứng dưới chân kim tự tháp, cảm nhận cái nóng của đá vôi. Theo UNESCO, công trình này hoàn thành vào khoảng thế kỷ hai mươi sáu trước Công nguyên.",
             "shots": shots("limestone"), "nlp_techniques": ["vak_sensory", "meta_model_specificity"]},
            {"heading": "Kết", "narration": "Khi bạn hiểu cách họ giải bài toán này, bạn sẽ nhìn mọi công trình lớn theo cách khác.",
             "shots": shots("desert sunset"), "nlp_techniques": ["presupposition", "future_pacing", "chunking"]},
        ],
        "facts": [{"claim": "Hoàn thành khoảng thế kỷ 26 TCN", "status": "confirmed", "source_url": SRC, "source_name": "UNESCO"}],
        "shorts": [{"title": "2,3 triệu khối đá không cần cẩu?", "narration": "Kim tự tháp Giza có khoảng hai triệu ba trăm nghìn khối đá. Không có cần cẩu. Đây là cách họ làm.",
                    "shots": shots("pyramid")}],
        "open_questions": ["Số công nhân chính xác"],
    },
}
SCRIPTS["ja"] = {**SCRIPTS["vi"], "title": "ギザの大ピラミッドはどう建てられた？", "thumbnail_text": "230万個の石",
                 "segments": [{**s, "narration": t} for s, t in zip(SCRIPTS["vi"]["segments"], [
                     "二百三十万個の石。クレーンはありません。では、どうやって建てたのでしょうか。",
                     "ユネスコによると、この建造物は紀元前二十六世紀ごろに完成しました。石灰岩の熱を感じてみてください。",
                     "この問題の解き方がわかると、大きな建物の見え方が変わります。"])],
                 "shorts": [{"title": "クレーンなしで230万個？", "narration": "ギザの大ピラミッドには約二百三十万個の石があります。その方法をご紹介します。",
                             "shots": shots("pyramid")}]}


def main():
    footage.find_for_shot = fake_find
    voice.synthesize = fake_tts
    channel = get_channel("cong-trinh")
    research = {"notes": f"[CONFIRMED] completed c. 26th century BC | source: {SRC}", "sources": []}
    topic = {"landmark": "Great Pyramid of Giza", "country": "Egypt", "angle": "Xây thế nào"}
    base = TMP / "out"
    for m in ("vi", "ja"):
        r = pipeline.produce_market(topic, channel, m, research, base, script=SCRIPTS[m])
        folder = Path(r["folder"])
        vid = folder / "video.mp4"
        assert vid.exists() and media_duration(vid) > 5, "video missing"
        assert (folder / "shorts" / "short_1.mp4").exists()
        assert (folder / "thumbnail.jpg").exists() and (folder / "DANG-BAI.txt").exists()
        dims = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                               "stream=width,height", "-of", "csv=p=0", str(folder / "shorts" / "short_1.mp4")],
                              capture_output=True, text=True).stdout.strip()
        assert dims == "1080,1920", dims
        print(f"OK [{m}] status={r['status']} long={media_duration(vid):.1f}s short={dims} → {folder}")
    print("TMP", TMP)


if __name__ == "__main__":
    main()
