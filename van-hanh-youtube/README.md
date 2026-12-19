# van-hanh-youtube — bộ vận hành 10 kênh địa danh

**Bắt đầu ở [VAN-HANH.md](VAN-HANH.md)**: cửa vào duy nhất, nối mọi phần dưới đây thành một luồng và ghi rõ việc nào nạp tệp nào.

Máy dựng video nằm ở `../dia-danh-studio/`. Thư mục này là phần phán đoán và lập kế hoạch đi kèm.

| Thư mục | Là gì | Dùng khi |
|---|---|---|
| `../.claude/skills/yt-*` | 11 skill: `yt-plan`, `yt-viral`, `yt-package`, `yt-seo`, `yt-chapters`, `yt-retention`, `yt-audit`, `yt-comment`, `yt-script`, `yt-shorts`, `yt-edit` (MIT, gốc Jakeschincariol/youtube-agent-skill) | Theo bảng ở `VAN-HANH.md` mục 4 |
| `youtube-agent-skill/` | Giấy phép, `voice.md` (hồ sơ giọng skill đọc trước), `tests/test_viet.py` | `voice.md` còn của kênh cũ, phải viết lại cho 10 kênh |
| `stop-slop/` | Chống văn AI: `SKILL.md`, `phrases.md`, `structures.md` | Rà tiêu đề, mô tả, kịch bản |
| `agents-video/` | 2 agent gốc: tối ưu video YouTube, dựng video ngắn | Tham khảo; bản dùng thật là `../.claude/agents/dd-youtube-optimizer.md`, `dd-video-editor.md` |

Không đưa vào đây tài liệu của kênh cũ hay nền tảng khác ngoài YouTube. Luật chung: `../BAN-DO-HE-THONG.md`.
