"""Write the upload kit: title, description (chapters, sources, credits), tags, review checklist."""
from __future__ import annotations

from pathlib import Path

LABELS = {
    "vi": {"chapters": "Mục lục", "sources": "Nguồn tham khảo", "credits": "Tư liệu hình ảnh",
           "voice": "Lời dẫn đọc bằng giọng tổng hợp (AI). Nội dung được nghiên cứu từ các nguồn liệt kê ở trên.",
           "status": {"confirmed": "xác nhận", "hypothesis": "giả thuyết", "legend": "truyền thuyết",
                      "estimate": "ước tính"}},
    "en": {"chapters": "Chapters", "sources": "Sources", "credits": "Footage credits",
           "voice": "Narration uses a synthetic (AI) voice. Facts are researched from the sources listed above.",
           "status": {"confirmed": "confirmed", "hypothesis": "hypothesis", "legend": "legend",
                      "estimate": "estimate"}},
    "ja": {"chapters": "チャプター", "sources": "参考資料", "credits": "映像・画像クレジット",
           "voice": "ナレーションは合成音声（AI）です。内容は上記の資料に基づいて調査しています。",
           "status": {"confirmed": "確認済み", "hypothesis": "仮説", "legend": "伝説", "estimate": "推定"}},
}


def _ts(sec: float) -> str:
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def chapters(starts: list[float], headings: list[str]) -> list[str]:
    rows, last = [], -999.0
    for t, hd in zip(starts, headings):
        if t - last >= 10 or not rows:   # YouTube: each chapter ≥ 10 s, first at 0:00
            rows.append(f"{_ts(0 if not rows else t)} {hd}")
            last = t
    return rows if len(rows) >= 3 else []


def credits_of(clusters: list[list[dict]]) -> list[str]:
    seen, out = set(), []
    for cl in clusters:
        for a in cl:
            k = a.get("page") or a["id"]
            if k not in seen:
                seen.add(k)
                out.append(f"- {a['credit']} — {a['page']}".rstrip(" —"))
    return out


def description(script: dict, market_id: str, chapter_rows: list[str], credit_rows: list[str]) -> str:
    L = LABELS.get(market_id, LABELS["en"])
    srcs, seen = [], set()
    for f in script["facts"]:
        u = f["source_url"]
        if u and u not in seen:
            seen.add(u)
            srcs.append(f"- {f['source_name']}: {u}")
    parts = [script["description_intro"].strip(), ""]
    if chapter_rows:
        parts += [f"{L['chapters']}:", *chapter_rows, ""]
    parts += [f"{L['sources']}:", *srcs, "", f"{L['credits']}:", *credit_rows, "", L["voice"], "",
              " ".join("#" + t.replace(" ", "") for t in script["tags"][:3])]
    text = "\n".join(parts)
    return text[:4900]  # YouTube limit 5000 characters


def write_kit(folder: Path, script: dict, market_id: str, report: dict, desc: str,
              shorts_meta: list[dict]) -> None:
    L = LABELS.get(market_id, LABELS["en"])
    tags = ", ".join(script["tags"])
    up = [
        "=== VIDEO DÀI ===",
        "Tệp: video.mp4  |  Ảnh bìa: thumbnail.jpg  |  Phụ đề: subtitles.srt (tải lên mục Phụ đề)",
        "", "TIÊU ĐỀ:", script["title"],
        "", "TIÊU ĐỀ DỰ PHÒNG (dùng để thử A/B):", *script["title_alternatives"],
        "", "MÔ TẢ:", desc,
        "", "THẺ (tags):", tags[:480],
        "", "CÀI ĐẶT KHI ĐĂNG:",
        "- Dành cho trẻ em: Không",
        "- Nội dung đã chỉnh sửa/tạo bằng AI (Altered content): chọn Không nếu chỉ có giọng AI đọc trên cảnh quay thật;"
        " chọn Có nếu video có cảnh/ảnh AI tạo trông như thật.",
        "- Ngôn ngữ video: " + market_id,
    ]
    for i, sm in enumerate(shorts_meta, 1):
        up += ["", f"=== SHORT {i} ===", f"Tệp: shorts/short_{i}.mp4", "Tiêu đề: " + sm["title"],
               "Mô tả: " + script["description_intro"].split(".")[0] + ". #Shorts"]
    (folder / "DANG-BAI.txt").write_text("\n".join(up), encoding="utf-8")

    rows = [f"# Kiểm tra trước khi đăng — {script['title']}", "",
            f"Trạng thái tự kiểm: **{report['status']}**  ·  độ dài lời dẫn: {report['narration_length']} {report['unit']}",
            "", "## Lỗi phải sửa", *(f"- {x}" for x in report["issues"] or ["(không có)"]),
            "", "## Cảnh báo nên xem", *(f"- {x}" for x in report["warnings"] or ["(không có)"]),
            "", "## Dữ kiện và nguồn (dò nhanh 5 phút)", "| # | Dữ kiện | Loại | Nguồn |", "|---|---|---|---|"]
    for i, f in enumerate(script["facts"], 1):
        rows.append(f"| {i} | {f['claim']} | {L['status'].get(f['status'], f['status'])} | {f['source_url']} |")
    rows += ["", "## Câu hỏi mở (chưa có nguồn, KHÔNG có trong lời dẫn)",
             *(f"- {q}" for q in script["open_questions"] or ["(không có)"]),
             "", f"Kỹ thuật NLP đã dùng: {', '.join(report['nlp_used'])}"]
    (folder / "KIEM-TRA.md").write_text("\n".join(rows), encoding="utf-8")
    status = "SAN-SANG-DANG" if report["status"] == "OK" else ("CAN-XEM" if report["status"] == "REVIEW" else "CAN-SUA")
    for old in folder.glob("_*.txt"):
        old.unlink()
    (folder / f"_{status}.txt").write_text(status, encoding="utf-8")
