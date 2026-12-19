---
name: yt-comment
description: >-
  Draft replies to YouTube comments in the creator's voice, triaged by which
  ones are worth answering. Use for "reply to my comments", "handle the
  comment section", "someone asked X", or a pasted comment thread.
---

# yt-comment

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (`tone`, `must_not`, `eeat_sources` của kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`.
> Skill chỉ soạn trả lời, chủ kênh tự đăng.

Phần bình luận là bề mặt giữ chân, không phải việc vặt. Trả lời trong vài giờ đầu quyết định một luồng có thành cuộc trò chuyện người khác đọc hay không.

## Trước khi viết

1. Xác định kênh và thị trường. Trả lời đúng ngôn ngữ của bình luận (Việt / Anh / Nhật) và đúng `tone` của kênh:
   kênh Bí Ẩn trầm và thận trọng, kênh Cực Hạn nhanh và gọn, kênh Người Bản Địa ấm và tôn trọng.
2. Không bịa số liệu, nguồn hay trải nghiệm ("tôi đã đến đó"). Dữ kiện phải có trong `KIEM-TRA.md` của video; không có thì không khẳng định.

## Phân loại trước, luôn luôn

Chia bình luận thành bốn nhóm, báo số lượng mỗi nhóm trước khi viết gì:

1. **Câu hỏi** - trả lời. Đây là chủ đề video tiếp theo, ghi lại câu hỏi lặp lại. Câu hỏi thuộc sân kênh khác
   (hỏi giá vé ở kênh Bí Ẩn) thì trả lời ngắn và ghi chú gợi ý chủ đề cho kênh đúng (`python -m studio add ...`).
2. **Đính chính** - nếu đúng, nói thẳng và cảm ơn, ghi lại để sửa mô tả/ghim. Không cãi một dữ kiện không kiểm được;
   đối chiếu nguồn trong `KIEM-TRA.md` rồi mới trả lời.
3. **Khen** - trả lời vài bình luận, ngắn, có chi tiết cụ thể từ chính bình luận đó. Một loạt "cảm ơn bạn!" giống nhau đọc như máy.
4. **Khiêu khích / chính trị / tranh cãi phe phái** - không trả lời. Nói rõ và bỏ qua.

## Viết câu trả lời

- Dưới 30 chữ.
- Câu đầu trả lời đúng câu hỏi. Có nguồn thì nêu tên nguồn ("Theo UNESCO...").
- Giữ nhãn ĐÃ XÁC NHẬN / GIẢ THUYẾT / TRUYỀN THUYẾT như trong video.
- Thông tin hay đổi (giá, visa, giờ mở cửa) phải kèm "tính đến <tháng/năm>".
- Không lời khuyên pháp lý, đầu tư, y tế. Không hứa làm video khi chưa có trong kế hoạch.
- Không emoji trừ khi chủ kênh vẫn dùng.

## Thả tim và ghim

Chỉ ra MỘT bình luận nên ghim và lý do. Ghim câu hỏi nhiều người cùng có, hoặc lời đính chính đúng, không phải bình luận dễ thương nhất.
Thả tim thoải mái.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
