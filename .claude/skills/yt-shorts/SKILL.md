---
name: yt-shorts
description: >-
  Find the Shorts hiding inside a long video and write them, using the
  transcript to pick self-contained moments. Use for "cut this into shorts",
  "clip this", "repurpose this video", "what should I clip".
---

# yt-shorts

> **Hệ thống 10 kênh Địa Danh Thế Giới:** trước khi chạy, đọc `van-hanh-youtube/youtube-agent-skill/voice.md` (bản gốc: `van-hanh-youtube/youtube-agent-skill/voice.md`), `dia-danh-studio/config/channels.yaml` (câu hỏi gốc, `must_not`, giọng, `nlp_focus` của từng kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`. Các file đó thắng chỉ dẫn trong file này. 10 kênh không bao giờ trùng nội dung: mỗi kênh chỉ trả lời câu hỏi gốc của mình. Mỗi kênh ra 3 bản thị trường (vi/en/ja), viết thẳng bằng ngôn ngữ đó. Skill chỉ viết, chủ kênh tự đăng. Tiết kiệm token: chạy script Python trước, chỉ đọc kết quả.

Short cắt từ video dài không phải "đoạn hay nhất". Nó là đoạn **đứng được một mình**, ít hơn nhiều.

**Tiết kiệm token:** studio đã viết và dựng sẵn Shorts cho mỗi video (`shorts_per_video` trong `channels.yaml`: 2, kênh Cực Hạn Địa Cầu 3), nằm ở `shorts/short_N.mp4` + `.srt`, lời dẫn 30-50 giây. Dùng skill này khi cần chọn lại đoạn hoặc viết lại hook cho một Short.

## Chọn đoạn

Đọc phụ đề (`.srt`) và tìm đoạn 30-50 giây thỏa cả ba:

1. Mở bằng một ý trọn. Câu đầu cần phút trước đó mới hiểu thì không phải Short.
2. Có cú xoay: một khẳng định, rồi bằng chứng hoặc chi tiết làm nó bất ngờ (con số có nguồn, so sánh dễ hình dung).
3. Kết bằng một câu chốt, không bỏ lửng.

Ứng viên tốt theo kênh: một kỷ lục + so sánh (Cực Hạn Địa Cầu), một bước kỹ thuật then chốt (Công Trình Không Tưởng), "ngày cuối cùng" của một thành cổ (Thành Phố Biến Mất), một món ăn và lý do nó ra đời ở đó (Hương Vị Địa Danh).
Short vẫn phải giữ câu hỏi gốc của kênh, không lấn sang kênh khác, và vẫn gắn nhãn ĐÃ XÁC NHẬN / GIẢ THUYẾT.

Xếp hạng, đưa top 5 kèm mốc thời gian và câu đầu để chủ kênh loại nhanh.

## Viết từng Short

- **Câu mở MỚI.** Câu của video dài giả định bối cảnh người xem Short không có. Viết câu thay và chấm bằng `../yt-script/hookscore.py`.
- **Chữ trên màn hình 2 giây đầu**, khác chữ với câu nói, bằng ngôn ngữ thị trường.
- **Điểm lặp**: câu cuối gợi lại câu đầu để video tự vòng.
- **Khung dọc 9:16**: ghi cảnh nào mất khi cắt từ 16:9 (flycam toàn cảnh thường mất hai bên, ưu tiên cận/đặc tả và flycam có chủ thể ở giữa).
- Tiêu đề Short kèm tên địa danh, mô tả kết bằng `#Shorts`, gợi xem video dài của chính kênh.

## Cổng duyệt

Skill không đăng gì. Skill viết, chủ kênh tự đăng. Mỗi lần chạy kết thúc bằng khối để copy, và dòng cuối luôn là câu hỏi: **dùng luôn, hay sửa?**
