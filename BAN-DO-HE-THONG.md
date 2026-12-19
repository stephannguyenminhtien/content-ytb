# Bản đồ hệ thống lõi kênh YouTube

Cập nhật 15/12/2026. Đây là cửa vào duy nhất: mỗi phiên làm việc chỉ đọc tệp này, rồi mở đúng phần cần dùng.

## Các phần và cách chúng nối nhau

| # | Phần | Thư mục | Vai trò | Nhánh (PR) |
|---|---|---|---|---|
| 1 | Địa Danh Studio | `dia-danh-studio/` + `.claude/agents/dd-*` | Máy dựng 10 kênh địa danh: lên kế hoạch, viết kịch bản NLP + E-E-A-T, lồng tiếng Việt/Anh/Nhật, dựng toàn-trung-cận có flycam, xuất video 8-15 phút + Shorts + gói đăng | `pr-1-dia-danh-studio` |
| 2 | Bộ vận hành YouTube | `van-hanh-youtube/` + `.claude/skills/yt-*` | 11 skill `yt-*` (lên kế hoạch, kịch bản, Shorts, SEO, chương, tiêu đề, giữ chân, bình luận, audit), công cụ lập kế hoạch, chống văn AI | `pr-2-van-hanh-youtube` |
| 4 | Nối hệ thống | tệp này, `CLAUDE.md` | Bản đồ và luật chung | `pr-4-noi-he-thong` |
| 5 | Trí tuệ tự học | `tri-tue/` + `dia-danh-studio/studio/tri_tue.py` | Học từ kịch bản đạt/bị loại, storyboard, đề tài, thông tin kênh → `TU-DUY.md` và gợi ý theo kênh ở NAS `00_TRI_NAO/Tu-duy/`; đội viết (`tools/day_chuyen.py`) đọc gợi ý mỗi lần viết | `pr-11-tri-tue` |

```
yt-plan (kế hoạch tuần, 10 kênh) ─► dd-trend-researcher / yt-viral (chọn địa danh, không trùng giữa 10 kênh)
        │
        ▼
dia-danh-studio: LAM-VIDEO-HOM-NAY.bat
   planner ─► scriptwriter (NLP + E-E-A-T, lý do để xem) ─► dd-fact-gate / eeat_check
   ─► voice (vi/en/ja theo quốc gia kênh) ─► footage (toàn-trung-cận, flycam) ─► assemble (8-15 phút + Shorts)
        │
        ▼
yt-package + yt-seo + yt-chapters ─► package.py ─► thư mục hoàn thành ─► chủ kênh tự đăng
        │
        ▼
yt-retention / dd-analytics-reporter (đo tuần) ─► quay lại yt-plan
```

## Chạy hằng ngày (tiết kiệm token)

1. Mở `dia-danh-studio/`, bấm `LAM-VIDEO-HOM-NAY.bat`. Phần dựng chạy bằng Python, không tốn token Claude.
2. Chỉ gọi agent/skill khi cần quyết định: chọn chủ đề tuần (`yt-plan`, 1 lần/tuần), duyệt sự thật (`dd-fact-gate`), đóng gói tiêu đề (`yt-package`).
3. Video xong nằm trong `dia-danh-studio/output/` ; video có `_SAN-SANG-DANG.txt` được chép (bằng tay, chưa có script) sang `D:\data cty\hoàn thành\<ngày>`; anh chỉ việc đăng.

## Luật chung

- Khóa API chỉ nằm trong `dia-danh-studio/.env` (đã chặn trong `.gitignore`). Không bao giờ đưa lên Git.
- Không đưa phần của kênh cũ (Facebook, TikTok) vào hệ thống này.
- Mỗi thay đổi đi qua một nhánh `pr-N-...` rồi gộp vào `main`.

## Việc còn mở

- Đã xong (PR 5): skill `yt-*` và tài liệu vận hành đã chuyển sang 10 kênh địa danh.
- Chưa có script tự chép video xong sang `D:\data cty\hoàn thành\<ngày>`.
- `hookscore.py` chưa chấm hook tiếng Nhật; bản tiếng Nhật cần đọc lại bằng tai.
- Repo GitHub riêng tư: `<owner>/content-ytb`. Đường ống vận hành: [docs/DUONG-ONG-VAN-HANH.md](docs/DUONG-ONG-VAN-HANH.md).
