---
name: yt-plan
description: >-
  Plan a week or a month of YouTube uploads - what to post, when, and in
  what order, sized to the creator's actual capacity. Use for "plan my
  week", "content calendar", "what should I post", "I have no idea what to
  make next".
---

# yt-plan

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (câu hỏi gốc, `pillars`, `must_not`, `cooldown_days`) và `dia-danh-studio/prompts/nlp_eeat_framework.md`.
> Ưu tiên chạy script, không để Claude làm tay. Skill chỉ lên kế hoạch, chủ kênh tự đăng.

Kế hoạch không vừa với tuần là danh sách hối tiếc. Hỏi hai câu trước khi viết: **mỗi tuần anh có bao nhiêu giờ để duyệt và đăng**,
và **trong `output/` đang có gì làm dở** (`_CAN-XEM.txt`, `_CAN-SUA.txt`).

## Lấy chủ đề bằng script, không nghĩ tay

```bash
cd dia-danh-studio
python -m studio queue all            # xem hàng chờ hiện có
python -m studio plan <kênh> -n 10    # thêm chủ đề, tự loại địa danh kênh khác đã dùng (registry)
python -m studio add cong-trinh "Panama Canal" "Panama" "Âu tàu nâng tàu 26 mét hoạt động ra sao"   # thêm tay, không tốn AI
```

Claude chỉ chọn và xếp lịch từ hàng chờ. Mỗi chủ đề phải: trả lời đúng câu hỏi gốc của kênh, không chạm `must_not`,
không trùng địa danh kênh khác trong `cooldown_days` (180 ngày), và có một câu "lý do để xem" rõ ràng. Không ghi được câu đó thì bỏ chủ đề.

## Hình dạng một tuần (mỗi kênh)

- **Một video dài 8-15 phút.** Video cả tuần dồn sức cho. Đăng vào ngày giờ analytics của kênh/thị trường đó báo tốt nhất -
  hỏi số liệu, không mặc định. Ba thị trường (vi / en / ja) là ba bản đăng riêng, xếp theo giờ vàng từng nước.
- **Shorts cắt từ video dài**, không viết riêng: 2 cái (kênh Cực Hạn 3), theo `shorts_per_video`. `/yt-shorts` tìm đoạn cắt.
- Ngày trống là có chủ đích: chúng giúp những ngày có video sống sót qua một tuần tệ.

Nhìn cả mạng 10 kênh trong một bảng để chắc không có hai kênh đăng cùng địa danh cùng tuần.

## Trả lại gì

Bảng: ngày, kênh, thị trường, định dạng, tiêu đề tạm, một câu lời hứa (`why_watch` áp vào địa danh), và trạng thái
(chưa làm / đã dựng / cần sửa / sẵn sàng đăng). Cuối bảng là dòng thật: tuần này tốn bao nhiêu giờ duyệt và đăng,
và nếu tuần trục trặc thì bỏ gì trước.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
