---
name: yt-retention
description: >-
  Read a YouTube Studio audience-retention export and find where viewers
  actually leave, then say what to change. Use for "why do people stop
  watching", "my retention is bad", a pasted retention chart or CSV, or "fix
  my pacing".
---

# yt-retention

> **Hệ thống 10 kênh Địa Danh Thế Giới:** trước khi chạy, đọc `van-hanh-youtube/youtube-agent-skill/voice.md` (bản gốc: `van-hanh-youtube/youtube-agent-skill/voice.md`), `dia-danh-studio/config/channels.yaml` (câu hỏi gốc, `must_not`, giọng, `nlp_focus` của từng kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`. Các file đó thắng chỉ dẫn trong file này. 10 kênh không bao giờ trùng nội dung: mỗi kênh chỉ trả lời câu hỏi gốc của mình. Mỗi kênh ra 3 bản thị trường (vi/en/ja), viết thẳng bằng ngôn ngữ đó. Skill chỉ viết, chủ kênh tự đăng. Tiết kiệm token: chạy script Python trước, chỉ đọc kết quả.

Biểu đồ giữ chân là phản hồi trung thực duy nhất YouTube cho. Chạy script, không đọc biểu đồ bằng mắt:

```bash
python retention.py retention.csv --duration 720
python retention.py retention.csv --transcript phu-de.srt   # in câu lời dẫn tại mỗi chỗ tụt
```

Lấy file: Studio → video → Analytics → Engagement → biểu đồ giữ chân → biểu tượng tải → "Audience retention".
Mỗi thị trường (vi/en/ja) là một video riêng: đọc riêng từng bản, không gộp.

## Ba vấn đề khác nhau

- **HOOK LEAK** - mất bao nhiêu trong 30 giây đầu. Dưới 25% là khỏe. Luôn sửa trước, và luôn sửa ở 15 giây đầu của lời dẫn (hook chưa nói lý do để xem, hoặc hình mở không phải cảnh mạnh nhất), không phải ở khâu dựng.
- **CLIFFS** - tụt dốc tại một khoảnh khắc. Thường là: chuyển khối không có vòng lặp mở, đoạn bối cảnh quá dài, một cảnh tĩnh/ảnh lặp kéo dài, hoặc nội dung lấn sang câu hỏi của kênh khác. Có `--transcript` thì script in câu đang đọc ở đó.
- **SLIDE** - rỉ đều ở giữa. Đó là nhịp: cụm cảnh quá dài, thiếu cận/đặc tả, thiếu flycam chuyển đoạn. Sửa bằng cắt, không viết lại.

## Trả về

Nêu MỘT chỗ rò lớn nhất và MỘT thay đổi cho nó, kèm mốc thời gian. Không đưa danh sách năm việc. Nếu hook khỏe và slide phẳng, nói video ổn, vấn đề là tiêu đề/thumbnail, chuyển sang `/yt-package`.
Bài học rút ra ghi theo kênh (vd. "Cực Hạn Địa Cầu: mục 4 của top luôn tụt, rút ngắn") để studio dùng cho video sau.

## Cổng duyệt

Skill không đăng gì. Skill viết, chủ kênh tự đăng. Mỗi lần chạy kết thúc bằng khối để copy, và dòng cuối luôn là câu hỏi: **dùng luôn, hay sửa?**
