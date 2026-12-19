---
name: yt-viral
description: >-
  Find what is actually working in the user's niche on YouTube and rank it
  by how far each video beat its own channel, then name the formula. Use for
  "what's working right now", "find viral videos in my niche", "why did this
  blow up", competitor research, or a swipe file.
---

# yt-viral

> **Hệ thống 10 kênh Địa Danh Thế Giới:** trước khi chạy, đọc `van-hanh-youtube/youtube-agent-skill/voice.md` (bản gốc: `van-hanh-youtube/youtube-agent-skill/voice.md`), `dia-danh-studio/config/channels.yaml` (câu hỏi gốc, `must_not`, giọng, `nlp_focus` của từng kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`. Các file đó thắng chỉ dẫn trong file này. 10 kênh không bao giờ trùng nội dung: mỗi kênh chỉ trả lời câu hỏi gốc của mình. Mỗi kênh ra 3 bản thị trường (vi/en/ja), viết thẳng bằng ngôn ngữ đó. Skill chỉ viết, chủ kênh tự đăng. Tiết kiệm token: chạy script Python trước, chỉ đọc kết quả.

Lượt xem thô xếp hạng độ lớn kênh, không xếp hạng ý tưởng. Script này xếp theo **bội số so với trung vị của chính kênh đó**:

```bash
python swipe.py collected.json --min 2.0
python swipe.py collected.json --min 2.0 --json   # gọn, ít token
```

## Thu thập đầu vào

Cần ít nhất **4 video mỗi kênh**, không thì trung vị vô nghĩa và script tự bỏ qua kênh đó, có báo. Cách nhanh nhất: `yt-dlp --flat-playlist -J <URL kênh>`, hoặc trang công khai, hoặc danh sách tay.

```json
[{"channel":"...","title":"...","views":412000,"url":"...","duration":613}]
```

Chọn đối thủ **theo từng kênh trong mạng** và theo thị trường (kênh địa danh tiếng Việt, kênh tài liệu tiếng Anh, kênh 地理/世界遺産 tiếng Nhật). Ví dụ: kênh bí ẩn khảo cổ cho Bí Ẩn Địa Danh, kênh mega-project cho Công Trình Không Tưởng, kênh bản đồ/địa chính trị trung lập cho Vì Sao Nó Ở Đó. Ưu tiên video 8-15 phút cho khớp định dạng.

**Đọc, không cào.** Chỉ danh sách công khai, không dùng phiên đăng nhập, không dùng tài khoản của chủ kênh.

## Đọc kết quả

Bội số là tín hiệu. Dòng công thức là phán đoán về TIÊU ĐỀ, so với [21 công thức](../yt-script/hooks.json) (có mẫu tiếng Việt), không phải lời giải thích vì sao video thắng; nói rõ điều đó khi trình bày.

Trả về: top 5 kèm bội số, công thức mỗi cái, và MỘT điểm cấu trúc chung. Rồi câu khó hơn: cái nào kênh nào trong mạng làm được, **gán cho đúng một kênh** theo câu hỏi gốc (không để hai kênh cùng làm một ý), và có đủ nguồn E-E-A-T không. Chủ đề chọn được thì thêm vào hàng chờ, không tốn AI:
`python -m studio add <kênh> "<địa danh tiếng Anh>" "<quốc gia>" "<góc kể>"` (chạy trong `dia-danh-studio`; bộ đăng ký sẽ chặn nếu địa danh đang trong thời gian chờ của kênh khác).

## Cổng duyệt

Skill không đăng gì. Skill viết, chủ kênh tự đăng. Mỗi lần chạy kết thúc bằng khối để copy, và dòng cuối luôn là câu hỏi: **dùng luôn, hay sửa?**
