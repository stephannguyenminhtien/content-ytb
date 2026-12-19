---
name: yt-package
description: >-
  Write and lint the title and thumbnail for a YouTube video as one pairing,
  checking truncation, duplication and vagueness before publish. Use for
  "title ideas", "what should I call this", "thumbnail text", "my CTR is
  bad", packaging, or any request to rename or repackage an existing video.
---

# yt-package

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (câu hỏi gốc, `why_watch`, `thumbnail_style` của kênh) và mục C trong `dia-danh-studio/prompts/nlp_eeat_framework.md`.
> Dây chuyền đã tạo tiêu đề + tiêu đề dự phòng trong `DANG-BAI.txt`; skill này để kiểm lại hoặc viết lại. Skill chỉ viết, chủ kênh tự đăng.

Tiêu đề và ảnh bìa là MỘT đơn vị. Viết riêng là lý do bao bì hỏng: ảnh bìa lặp lại tiêu đề, nửa bề mặt bấm nói một điều hai lần.

```bash
python3 title.py --title "Kim tự tháp Giza: kéo 2,3 triệu khối đá lên bằng gì?" --thumb "DỐC XOẮN ỐC?"
python3 title.py titles.txt            # mỗi dòng một tiêu đề, xếp hạng
# Windows: đặt PYTHONIOENCODING=utf-8 nếu báo lỗi UnicodeEncodeError khi in tiếng Việt/Nhật
```

## Trước khi viết

1. Xác định kênh và thị trường. Mỗi thị trường viết tiêu đề riêng bằng tiếng nước đó (vi / en / ja), không dịch máy từ bản Việt.
2. Tiêu đề phải trả lời câu hỏi gốc của kênh, không phải của kênh khác. Cùng địa danh Machu Picchu:
   kênh Công Trình hỏi "xây không vữa thế nào", kênh Thành Phố Biến Mất hỏi "vì sao bị bỏ hoang".
3. Không bịa số. Con số trên tiêu đề/ảnh bìa phải có trong `facts` kèm nguồn. Tiêu đề và ảnh bìa phải được nội dung video chứng minh (không giật tít sai).

## Luật script kiểm, và lý do

- **60 ký tự** là chỗ tìm kiếm desktop cắt, **40** là feed di động. Báo cả hai vì hỏng khác nhau: desktop mất đuôi, di động có thể mất chủ thể.
  Vì vậy **tên địa danh nằm trong 40 ký tự đầu**.
- **Ảnh bìa không lặp tiêu đề.** Khác chữ, cùng lời hứa.
- **Tối đa 3 chữ trên ảnh bìa** (tiếng Nhật: tối đa ~8 ký tự). Ở cỡ feed chữ thứ tư là vệt xám.
- **Một con số, một tên riêng hoặc một năm** thắng mọi tính từ ("bí mật", "kinh hoàng", "khủng").
- **Tối đa 2 chữ viết hoa toàn bộ** trước khi tiêu đề trông như spam.

## Viết mười, giữ hai

Viết 10 tiêu đề, chạy hết qua `title.py`, cho chủ kênh xem top 3 kèm điểm và lỗi cụ thể của từng cái. Với tiêu đề thắng, viết brief ảnh bìa:
cảnh (ưu tiên flycam/toàn cảnh hoặc cận chi tiết gây tò mò, đúng `visual` của kênh), 3 chữ, màu chữ/nền theo `thumbnail_style`,
và nền phải làm gì để giữ tương phản ở cỡ feed. Không dùng mặt người bản địa/trẻ em làm ảnh bìa khi không có quyền.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
