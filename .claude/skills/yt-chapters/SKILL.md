---
name: yt-chapters
description: >-
  Write YouTube chapters from a transcript, validated against YouTube's own
  rules so they actually render. Use for "add chapters", "timestamps",
  "break this video into sections".
---

# yt-chapters

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (câu hỏi gốc, `structure`, `tone` của kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`.
> Ưu tiên chạy script, không để Claude làm tay. Skill chỉ viết, chủ kênh tự đăng.

Video do `dia-danh-studio` dựng đã có chương sẵn trong `DANG-BAI.txt` (lấy từ tiêu đề từng khối của kịch bản).
Chỉ dùng skill này khi: video không qua dây chuyền, cần chia lại chương, hoặc chương tự sinh bị YouTube từ chối.

```bash
python3 chapters.py dia-danh-studio/output/<kênh>/<ngày>_<địa-danh>/vi/subtitles.srt --target 8
```

## Luật bắt buộc

Danh sách sai một luật thì YouTube không hiện chương, khối chữ chỉ nằm im trong mô tả:

- Dòng đầu phải là **00:00**.
- Ít nhất **3** chương.
- Mỗi chương dài ít nhất **10 giây**.

Script kiểm cả ba và báo khi danh sách không hợp lệ, thay vì để anh dán vào.

## Đặt lại tên từng dòng

`chapters.py` tìm RANH GIỚI tốt (chấm các khoảng dừng theo độ đổi từ vựng hai bên). Tên nó in ra chỉ là từ khóa, là bản nháp.
Viết lại mỗi tên thành lời hứa của đoạn đó, 3-5 chữ, đúng ngôn ngữ thị trường (vi / en / ja) và bám `structure` của kênh.
Ví dụ kênh Công Trình, Kênh đào Panama: "Bài toán chênh 26 mét" → "Âu tàu nâng tàu ra sao" → "Con số then chốt".

Nêu tên thực thể chính (địa danh) ở ít nhất một chương để hỗ trợ SEO. Chương cũng là công cụ chẩn đoán retention:
đoạn nào không gọi tên được bằng 5 chữ thì đó là hai đoạn, hoặc là phần thừa.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
