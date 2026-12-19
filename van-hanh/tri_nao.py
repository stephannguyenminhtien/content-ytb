"""Build the Obsidian "brain" for the 10-channel landmark system: interlinked notes (pipeline, tree, teams, agents,
channels, rules, memory) plus a pipeline canvas. Generated from the repo, so it can be rebuilt after every change.

  python3 van-hanh/tri_nao.py OUT_DIR        # e.g. /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO

Notes in Bo-nho/ (memory) are written by hand in van-hanh/tri-nao-bo-nho/ and copied as they are.
Never writes keys or anything from .env.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
APP = REPO / "dia-danh-studio"
MEMORY_SRC = Path(__file__).resolve().parent / "tri-nao-bo-nho"

TEAMS = [  # (note, role, program, does, reads, writes, log)
    ("Doi-writer", "writer", "tools/day_chuyen.py --khong-dung",
     "Đề tài → nghiên cứu Wikipedia → kịch bản EN + VI (Gemini miễn phí → máy cục bộ qwen3:8b → Claude viết thay) → kiểm nguồn.",
     "Hang-de-tai", "Hang-ra-soat", "07_NHAT_KY/day-chuyen.log"),
    ("Doi-fetcher", "fetcher", "tools/tai_canh.py + tools/kiem_hinh.py",
     "Rà kịch bản (storyboard + Gemini xem ô), đạt thì chuyển sang hàng chờ dựng, rồi tải cảnh thật trước cho builder.",
     "Hang-ra-soat", "Hang-cho-dung", "07_NHAT_KY/tai-canh.log"),
    ("Doi-builder", "builder", "tools/xoay_vong.py + tools/dung_v6.py",
     "Dựng hình + giọng EN, thêm giọng VI, Shorts, bản điện thoại, kiểm xuất, ghi BAO-CAO.md, báo bot Zalo, dọn clip thô của tập đã dựng.",
     "Hang-cho-dung", "Thanh-pham", "07_NHAT_KY/xoay-vong.log"),
    ("Doi-fixer", "fixer", "tools/tu_sua.py",
     "5 phút/lần: gỡ tải treo, xóa cache hỏng, diệt tập treo, mở khóa mồ côi, bật lại đội chết, gắn lại NAS, lưu tạm khi NAS lỗi, giữ ≥ 10 đề tài.",
     "Hang-de-tai", "Bao-loi", "07_NHAT_KY/tu-sua.log"),
    ("Bot-Zalo", "bot", "tools/bot_zalo.py + tools/lenh_zalo.py",
     "ĐẦU TÀU: nhận lệnh của anh, thực thi, giao việc cho agency agent, và là nơi duy nhất báo cáo cho anh.",
     "Thanh-pham", "Bao-loi", "~/DIA_DANH_STUDIO/logs/bot.out"),
    ("Doi-xem", "xem", "python -m http.server 8781",
     "Cho anh xem video xong qua Tailscale.", "Thanh-pham", "Thanh-pham", "~/DIA_DANH_STUDIO/logs/xem.out"),
]

QUEUES = [  # (note, folder, meaning, writer, reader)
    ("Hang-de-tai", "06_DU_LIEU/de-tai.json", "Đề tài chờ viết (luôn giữ ≥ 10).", "Doi-fixer", "Doi-writer"),
    ("Hang-ra-soat", "06_DU_LIEU/kich-ban-ra-soat/", "Kịch bản đã viết, chờ rà hình.", "Doi-writer", "Doi-fetcher"),
    ("Hang-cho-dung", "06_DU_LIEU/kich-ban-cho/", "Đã qua cổng, chờ tải cảnh và dựng. Dấu: .tai-xong, khóa .dang-dung.",
     "Doi-fetcher", "Doi-builder"),
    ("Hang-tam-dung", "06_DU_LIEU/kich-ban-tam-dung/", "Trượt cổng, kèm .LY-DO.txt. Agent sửa rồi trả về ra-soát.",
     "Doi-fetcher", "dd-pipeline-orchestrator"),
    ("Thanh-pham", "05_DAU_RA/KENH/<kênh>/<yyyy-mm-dd>_<slug>/", "CHỈ thứ để đăng: video.mp4 + DANG-BAI.txt (mô tả), CREDITS.txt, thumbnail.jpg, shorts/. Thứ khác không để ở đây (luật R6).",
     "Doi-builder", "Bot-Zalo"),
]


def note(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")


def channels() -> dict[str, tuple[str, str]]:
    src = (APP / "tools" / "day_chuyen.py").read_text(encoding="utf-8")
    block = src[src.index("CHANNELS = {"):src.index("\n}", src.index("CHANNELS = {"))]
    return {m[0]: (m[1], m[2]) for m in re.findall(r'"([a-z-]+)": \("([a-z-]+)", "([^"]+)"\)', block)}


def agents() -> list[tuple[str, str, str]]:
    out = []
    for f in sorted((REPO / ".claude" / "agents").glob("dd-*.md")):
        m = re.search(r'^description:\s*"\[10 kênh địa danh \| ([^\]]+)\] (.*?) Gốc:', f.read_text(encoding="utf-8"), re.M)
        if m:
            out.append((f.stem, m.group(1).strip(), m.group(2).strip()))
    return out


def build(out: Path) -> None:
    rules = __import__("yaml").safe_load((APP / "config" / "quy-tac.yaml").read_text(encoding="utf-8"))
    chans, ags = channels(), agents()
    prefix = rules["channels"]

    # ---- home
    note(out / "TRI-NAO.md", f"""
---
tags: [tri-nao, trang-chu]
---
# 🧠 Trí não hệ thống 10 kênh địa danh

Bản đồ sống của hệ thống. Mở **Graph view** để thấy toàn bộ liên kết; mở [[Duong-ong.canvas|Canvas đường ống]] để xem sơ đồ.

## Chỉ huy
[[QUY-TAC-COT-LOI|Luật gốc]] · [[Chuoi-chi-huy]] · [[Bot-Zalo]] (đầu tàu) → [[dd-pipeline-orchestrator]] (phân phối)

## Đường ống
[[Duong-ong]] · [[Vong-doi-mot-tap]] · [[Cong-chat-luong]] · [[Luu-tam-NAS]] · [[Bao-loi]] · [[Kenh-ngoai]]

## Đội máy
{" · ".join(f"[[{t[0]}]]" for t in TEAMS)}

## Hàng chờ
{" · ".join(f"[[{q[0]}]]" for q in QUEUES)}

## Cây dữ liệu
[[Cay-thu-muc]] — máy chỉ giữ nền tảng, mọi dữ liệu trên NAS.

## Kênh ({len(chans)})
{" · ".join(f"[[Kenh-{c}]]" for c in chans)}

## Agent ({len(ags)})
[[Agent]]

## Bộ nhớ
[[Quyet-dinh-cua-anh]] · [[Bai-hoc]] · [[Viec-cho-anh]]
""")

    note(out / "Chuoi-chi-huy.md", """
---
tags: [tri-nao, chi-huy]
---
# Chuỗi chỉ huy

Chủ kênh → [[Bot-Zalo]] (đầu tàu: nhận lệnh, thực thi, báo cáo) → [[dd-pipeline-orchestrator]] (agency agent phân phối)
→ [[Agent|agent chuyên môn]] và [[Duong-ong|đội máy]] → kết quả quay về [[Bot-Zalo]] → anh.

```mermaid
flowchart TB
  A([Chủ kênh]) -->|lệnh| Z[Bot Zalo — đầu tàu]
  Z -->|giao việc| O{{dd-pipeline-orchestrator}}
  O --> AG[agent dd-*]
  O --> P[đội máy Python]
  AG --> O
  P --> O
  O -->|tổng hợp| Z -->|báo cáo| A
```

Quyền hạn từng tầng: [[QUY-TAC-COT-LOI]] mục R8.
""")

    # ---- pipeline
    note(out / "Duong-ong" / "Duong-ong.md", f"""
---
tags: [tri-nao, duong-ong]
---
# Đường ống

```mermaid
flowchart LR
  T[Hàng đề tài] -->|writer| RS[Hàng ra-soát]
  RS -->|fetcher: cổng hình| Q[Hàng chờ dựng]
  RS -->|trượt| P[Hàng tạm dừng]
  Q -->|fetcher tải cảnh, builder dựng| O[Thành phẩm]
  O --> Z[Bot Zalo báo anh]
  F[fixer] -.giám sát.-> RS & Q & O
```

| Bước | Đội | Từ | Sang |
|---|---|---|---|
""" + "\n".join(f"| {t[1]} | [[{t[0]}]] | [[{t[4]}]] | [[{t[5]}]] |" for t in TEAMS[:4]) + """

Chi tiết từng tập: [[Vong-doi-mot-tap]]. Cổng: [[Cong-chat-luong]]. Khi NAS lỗi: [[Luu-tam-NAS]]. Lỗi: [[Bao-loi]].
""")
    g = rules["gates"]
    note(out / "Duong-ong" / "Cong-chat-luong.md", f"""
---
tags: [tri-nao, cong]
---
# Cổng chất lượng

| Cổng | Ngưỡng | Ai kiểm |
|---|---|---|
| Đủ cảnh trước khi viết | ≥ {g['footage_min_clips']} clip đúng tên nơi, ≥ {g['footage_min_people']} có người | [[Doi-fixer]] |
| Storyboard | dự kiến ≥ {g['storyboard_min_seconds'] // 60}:{g['storyboard_min_seconds'] % 60:02d}, ≥ {int(g['real_video_share'] * 100)}% video thật, ≥ {int(g['people_share'] * 100)}% có người | [[Doi-fetcher]] |
| Gemini xem ô | ≥ {int(g['review_min_fit'] * 100)}% khớp lời, ≥ {int(g['review_min_place'] * 100)}% đúng nơi | [[Doi-fetcher]] |
| Kiểm nhạc (trước dựng) | chỉ CC0 / phạm vi công cộng / YouTube Audio Library / tự tạo; chặn Jamendo, CC BY, `_cam/`; chưa qua thì không dựng | [[Doi-builder]] (`studio/kiem_nhac.py`) |
| Kiểm xuất | ≥ {g['export_min_seconds'] // 60} phút, {g['export_lufs']} ± {g['export_lufs_tol']} LUFS, ≤ {g['export_max_black']} đoạn đen | [[Doi-builder]] |
| Kiểm quy tắc hằng ngày | xem [[QUY-TAC-COT-LOI]] | `tools/kiem_quy_tac.py` |

Trượt cổng → [[Hang-tam-dung]] → [[dd-visual-storyteller]] / [[dd-fact-gate]] sửa.
""")
    note(out / "Duong-ong" / "Vong-doi-mot-tap.md", """
---
tags: [tri-nao, vong-doi]
---
# Vòng đời một tập

1. **Đề tài** — [[Hang-de-tai]] ([[Doi-fixer]] đề xuất, [[dd-trend-researcher]] khi cần)
2. **Kịch bản** — [[Doi-writer]] → [[Hang-ra-soat]] (máy hết lượt: [[dd-narratologist]], [[dd-fact-gate]])
3. **Rà hình** — [[Doi-fetcher]] → [[Hang-cho-dung]] hoặc [[Hang-tam-dung]]
4. **Tải cảnh** — [[Doi-fetcher]]
5. **Kiểm nhạc rồi dựng** — [[Doi-builder]] chỉ chọn nhạc qua kiểm bản quyền ([[Cong-chat-luong]]) → [[Thanh-pham]]
6. **Gửi** — [[Bot-Zalo]] gửi video điện thoại cho anh; tập CẦN XEM → [[dd-video-qa]]
7. **Dọn** — chỉ clip thô của tập đã dựng ([[QUY-TAC-COT-LOI]] R1.3)
""")
    note(out / "Duong-ong" / "Luu-tam-NAS.md", f"""
---
tags: [tri-nao, nas]
---
# Lưu tạm khi NAS lỗi

- NAS mất → [[Doi-fixer]] trỏ `data/` `output/` về ổ Mac, báo [[Bot-Zalo]] một lần.
- Kho tạm tối đa {rules['mac']['standin_max_gb']} GB.
- NAS về → đẩy lên (không ghi đè bản mới hơn), kiểm đủ tệp, quay lại NAS, báo [[Bot-Zalo]].
- Liên quan: [[Cay-thu-muc]], [[Bao-loi]].
""")
    note(out / "Duong-ong" / "Bao-loi.md", """
---
tags: [tri-nao, loi]
---
# Báo lỗi

| Nguồn | Đi tới | Giới hạn |
|---|---|---|
| [[Doi-fixer]] dòng CẢNH BÁO trong `07_NHAT_KY/tu-sua.log` | [[Bot-Zalo]] | 1 tin/vấn đề/giờ |
| [[Doi-builder]] tập xong | [[Bot-Zalo]] kèm video | mỗi tập |
| Báo cáo định kỳ | [[Bot-Zalo]] | 3 giờ/lần |
| Kiểm quy tắc `07_NHAT_KY/kiem-quy-tac.md` | [[Bot-Zalo]] khi có lỗi | 1 lần/ngày |
| Lỗi lặp lại | [[dd-ops-maintainer]] → PR | khi cần |

Mọi báo cáo về anh đi qua [[Bot-Zalo]] ([[Chuoi-chi-huy]]).
""")

    note(out / "Duong-ong" / "Kenh-ngoai.md", """
---
tags: [tri-nao, kenh-ngoai]
---
# Nhận dựng cho kênh bên ngoài (luật R11)

```mermaid
flowchart TB
  K([Kênh ngoài muốn nhờ dựng]) --> Z[Bot Zalo báo anh]
  Z --> A{Anh quyết}
  A -->|ưu tiên| N[Nhận kịch bản vào kenh-ngoai/&lt;kênh&gt;/nhan]
  A -->|xếp hàng| N
  A -->|từ chối| X[Không nhận]
  N --> S{Đội kịch bản soát theo R4}
  S -->|chưa đạt| T[tra-lai + .LY-DO.txt → bên gửi viết lại] --> N
  S -->|đạt| R[kich-ban-ra-soat → mọi cổng như tập của hệ thống]
  R --> D[Dựng → 05_DAU_RA/KENH/ngoai-&lt;kênh&gt;]
```

- Quyết định của anh ghi ở `06_DU_LIEU/kenh-ngoai/<kênh>/DANG-KY.md` (`trang_thai: cho-anh-duyet | uu-tien | xep-hang | tu-choi`).
- Kịch bản đạt mang `meta.nguon: kenh-ngoai/<kênh>` và `meta.duyet_kich_ban`. Không có duyệt thì không dựng.
- Ai làm: [[Bot-Zalo]] báo và nhận quyết định · [[Doi-writer]], [[dd-fact-gate]], [[dd-narratologist]] soát · rồi vào [[Hang-ra-soat]].
- Luật đầy đủ: [[QUY-TAC-COT-LOI]] R11. Kiểm tự động báo khi nhận kịch bản lúc anh chưa đồng ý hoặc kịch bản chưa soát.
""")

    # ---- teams and queues
    for n, role, prog, does, reads, writes, log in TEAMS:
        note(out / "Doi" / f"{n}.md", f"""
---
tags: [tri-nao, doi]
vai: {role}
---
# {"Bot Zalo (đầu tàu)" if role == "bot" else "Đội " + role}

- **Chương trình:** `{prog}` (chạy bằng `tools/dich_vu.sh {role}`)
- **Việc:** {does}
- **Đọc:** [[{reads}]] · **Ghi:** [[{writes}]]
- **Nhật ký:** `{log}`
- Thuộc: [[Duong-ong]] · Luật: [[QUY-TAC-COT-LOI]]
""")
    for n, folder, mean, w, r in QUEUES:
        note(out / "Hang-cho" / f"{n}.md", f"""
---
tags: [tri-nao, hang-cho]
---
# {n.replace('-', ' ')}

- **Thư mục NAS:** `{folder}`
- **Ý nghĩa:** {mean}
- **Ai ghi:** [[{w}]] · **Ai đọc:** [[{r}]]
- Cây: [[Cay-thu-muc]]
""")

    # ---- tree
    tree_lines = "\n".join(f"- `{d}`" for d in rules["tree"])
    note(out / "Cay-thu-muc.md", f"""
---
tags: [tri-nao, cay]
---
# Cây thư mục

**Máy (Mac mini):** mã, cấu hình, `.env`, dịch vụ nền, nhật ký dịch vụ. Không giữ dữ liệu.
**NAS `NAS_DATA/KENH_YTB_DIA_DANH`:** mọi dữ liệu, đọc ghi trực tiếp.

```
KENH_YTB_DIA_DANH/
├── 00_TRI_NAO/        ← trí não này
├── 02_NHAC_NEN/       ← nhạc + GHI-CONG-NHAC.txt; _cam/ = bài bị cấm
├── 05_DAU_RA/KENH/<kênh>/<yyyy-mm-dd>_<slug>/   ← [[Thanh-pham]]
├── 06_DU_LIEU/        ← [[Hang-de-tai]], [[Hang-ra-soat]], [[Hang-cho-dung]], [[Hang-tam-dung]], cache/
└── 07_NHAT_KY/        ← nhật ký đội, kiem-quy-tac.md
```

Thư mục bắt buộc (kiểm tự động):
{tree_lines}

Tên tệp: `<yyyymmddHHMM>_<tiền tố>-<nơi>.json` · Tên tập: `<yyyy-mm-dd>_<slug>` ([[QUY-TAC-COT-LOI]] R3). Lưu tạm: [[Luu-tam-NAS]].
""")

    # ---- channels
    for c, (build_id, style) in chans.items():
        note(out / "Kenh" / f"Kenh-{c}.md", f"""
---
tags: [tri-nao, kenh]
tien-to: {prefix.get(c, '')}
---
# Kênh {c}

- **Tiền tố đề tài:** `{prefix.get(c, '?')}` · **Bộ giọng/nhạc:** `{build_id}`
- **Phong cách:** {style}
- **Thành phẩm:** `05_DAU_RA/KENH/{c}/` → [[Thanh-pham]]
- Đóng gói: [[dd-youtube-optimizer]] · [[dd-seo-specialist]]
""")

    # ---- agents
    by_step: dict[str, list[str]] = {}
    for name, step, role in ags:
        by_step.setdefault(step, []).append(name)
        note(out / "Agent" / f"{name}.md", f"""
---
tags: [tri-nao, agent]
khau: "{step}"
---
# {name}

- **Khâu:** {step}
- **Việc:** {role}
- **Nhận việc từ:** [[dd-pipeline-orchestrator]] (do [[Bot-Zalo]] giao) · báo kết quả về orchestrator
- Định nghĩa đầy đủ: `.claude/agents/{name}.md` (gốc msitarzewski/agency-agents, MIT)
""")
    note(out / "Agent" / "Agent.md", "---\ntags: [tri-nao, agent]\n---\n# Agent theo khâu\n\n"
         + "\n".join(f"- **{s}:** " + " · ".join(f"[[{a}]]" for a in names) for s, names in by_step.items())
         + "\n\nĐiều phối: [[Chuoi-chi-huy]]. Chỉ vào ở điểm ngoại lệ, không tốn token khi chạy thường.")

    # ---- memory (hand-written)
    if MEMORY_SRC.is_dir():
        for f in MEMORY_SRC.glob("*.md"):
            shutil.copy2(f, (out / "Bo-nho").mkdir(parents=True, exist_ok=True) or out / "Bo-nho" / f.name)

    # ---- canvas
    nodes, edges = [], []

    def node(i, file, x, y, w=260, h=140, color=None):
        n = {"id": i, "type": "file", "file": f"KENH_YTB_DIA_DANH/00_TRI_NAO/{file}", "x": x, "y": y, "width": w, "height": h}
        if color:
            n["color"] = color
        nodes.append(n)

    def edge(a, b, label=""):
        edges.append({"id": f"{a}-{b}", "fromNode": a, "toNode": b, "fromSide": "bottom", "toSide": "top", "label": label})

    node("anh", "Chuoi-chi-huy.md", 520, -560, 300, 160, "6")
    node("bot", "Doi/Bot-Zalo.md", 520, -340, 300, 180, "1")
    node("orc", "Agent/dd-pipeline-orchestrator.md", 520, -100, 300, 160, "5")
    node("ag", "Agent/Agent.md", 1000, -100, 300, 200, "5")
    xs = [0, 340, 680, 1020, 1360]
    for i, (q, *_rest) in enumerate(QUEUES):
        node(q, f"Hang-cho/{q}.md", xs[i], 380, 300, 160, "4")
    for i, t in enumerate(("Doi-writer", "Doi-fetcher", "Doi-builder", "Doi-fixer")):
        node(t, f"Doi/{t}.md", [170, 510, 1190, 1700][i], 140, 280, 180, "2" if t != "Doi-fixer" else "3")
    edge("anh", "bot", "lệnh"), edge("bot", "orc", "giao việc"), edge("orc", "ag", "phân phối")
    for t, a, b in (("Doi-writer", "Hang-de-tai", "Hang-ra-soat"), ("Doi-fetcher", "Hang-ra-soat", "Hang-cho-dung"),
                    ("Doi-builder", "Hang-cho-dung", "Thanh-pham")):
        edge("orc", t, ""), edge(t, b, "ghi")
    edges.append({"id": "tp-bot", "fromNode": "Thanh-pham", "toNode": "bot", "fromSide": "right", "toSide": "right", "label": "báo cáo"})
    edges.append({"id": "rs-td", "fromNode": "Hang-ra-soat", "toNode": "Hang-tam-dung", "fromSide": "right", "toSide": "left",
                  "label": "trượt cổng"})
    (out / "Duong-ong.canvas").write_text(json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    target = Path(sys.argv[1])
    build(target)
    print("Đã tạo", sum(1 for _ in target.rglob("*.md")), "ghi chú +", "Duong-ong.canvas", "→", target)
