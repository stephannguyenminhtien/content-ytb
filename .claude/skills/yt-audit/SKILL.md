---
name: yt-audit
description: >-
  Audit a YouTube channel end to end - packaging, consistency, the first
  fifteen seconds, and what to fix first. Use for "audit my channel", "why
  isn't my channel growing", "review my videos", or a pasted channel URL.
---

# yt-audit

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (câu hỏi gốc, `why_watch`, `must_not`, `tone` của kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`.
> Hai file này thắng mọi chỉ dẫn bên dưới. Ưu tiên chạy script Python, không để Claude làm tay. Skill chỉ viết, chủ kênh tự đăng.

Bản audit liệt kê hai mươi lỗi là cách né lỗi quan trọng nhất. Bản này kết thúc bằng MỘT việc cần sửa.

## Trước khi viết

1. Xác định kênh (id trong `channels.yaml`) và thị trường (vi / en / ja). Audit từng thị trường riêng:
   bản tiếng Nhật thua vì tiêu đề không phải lỗi của bản tiếng Việt.
2. Không bịa số liệu, kết quả hay nguồn. Thiếu số (CTR, retention, lượt xem) thì hỏi, hoặc nhận xét không kèm số.

## Xem gì, theo thứ tự

1. **Lý do để xem.** Mỗi video có trả lời đúng câu hỏi gốc của kênh và giữ lời hứa `why_watch` không? Video lấn sân
   kênh khác (kênh Công Trình kể chuyện ma, kênh Bí Ẩn hướng dẫn du lịch) là lỗi số một, vì 10 kênh sẽ ăn khách của nhau.
   Đối chiếu `must_not` và `dia-danh-studio/data/registry.json` (nếu có).
2. **10 tiêu đề gần nhất, đọc như một danh sách.** Chúng có hứa những điều khác nhau không? Chạy cả loạt qua
   `../yt-package/title.py`. Kênh mà tiêu đề nào cũng một khuôn ("Bí ẩn X chưa ai giải được") là lỗi định dạng, không phải lỗi tiêu đề.
3. **Ảnh bìa ở cỡ feed.** Thu nhỏ lại. Còn đọc được gì? Ba ảnh không đọc được thì đó là việc cần sửa, chưa cần xem gì khác.
4. **15 giây đầu của 3 video mới nhất.** Lấy từ `subtitles.srt`, chấm bằng `../yt-script/hookscore.py`.
   Hook phải là hình ảnh/con số/câu hỏi mạnh nhất, không chào hỏi, không giới thiệu kênh.
5. **E-E-A-T.** Đọc `KIEM-TRA.md` và `_CAN-SUA.txt` mà dây chuyền đã tạo (từ `studio/eeat_check.py`) thay vì đọc tay cả kịch bản:
   bịa trải nghiệm ("khi tôi đứng ở đó"), con số không nguồn, giả thuyết trình bày như sự thật.
6. **Hình ảnh.** Cảnh có đi theo cụm flycam/toàn → trung → cận không, hay toàn cảnh tĩnh lặp lại?
7. **Nhịp đăng và độ dài.** Không phải tần suất mà là ĐỀU. Video dài có nằm trong 8-15 phút không.
8. **Đường retention**, nếu xuất được: `/yt-retention`.

## Trả lại gì

- Một việc sửa lớn nhất, gọi tên rõ, kèm việc làm trong tuần này.
- Ba điều đang làm tốt để khỏi phá hỏng. Phải cụ thể: "cảnh flycam mở đầu Petra giữ người xem qua giây 30", không phải "hình đẹp".
- Điều CHƯA nên làm, và vì sao.

Không mở đầu bằng lời khen không thật, không kết thúc bằng danh sách hai mươi việc.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
