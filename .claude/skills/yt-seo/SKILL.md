---
name: yt-seo
description: >-
  Write the description, tags and search-facing text for a YouTube video,
  aimed at the query a real person types. Use for "write my description",
  "tags", "SEO", "help this video get found", "nobody is finding this".
---

# yt-seo

> **Hệ thống 10 kênh Địa Danh Thế Giới:** trước khi chạy, đọc `van-hanh-youtube/youtube-agent-skill/voice.md` (bản gốc: `van-hanh-youtube/youtube-agent-skill/voice.md`), `dia-danh-studio/config/channels.yaml` (câu hỏi gốc, `must_not`, giọng, `nlp_focus` của từng kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`. Các file đó thắng chỉ dẫn trong file này. 10 kênh không bao giờ trùng nội dung: mỗi kênh chỉ trả lời câu hỏi gốc của mình. Mỗi kênh ra 3 bản thị trường (vi/en/ja), viết thẳng bằng ngôn ngữ đó. Skill chỉ viết, chủ kênh tự đăng. Tiết kiệm token: chạy script Python trước, chỉ đọc kết quả.

Video địa danh là nội dung lâu dài (evergreen), nên tìm kiếm là đòn bẩy thật. Nhưng tiêu đề + thumbnail vẫn lớn hơn: nếu chúng yếu, sửa ở `/yt-package` trước.

**Tiết kiệm token:** studio đã sinh sẵn bộ đăng (tiêu đề, mô tả có Mục lục / Nguồn tham khảo / Tư liệu hình ảnh, thẻ) qua `studio/package.py`. Skill này chỉ soát và sửa bộ đó, không viết lại từ đầu.

## Quy tắc (NLP cho SEO: thực thể và ý định tìm kiếm)

- **Thực thể**: 1 thực thể chính (địa danh, quốc gia) + 5-10 thực thể liên quan (người, sự kiện, khái niệm), nhắc tên đầy đủ ít nhất một lần trong lời dẫn và mô tả.
- **Tiêu đề**: thực thể chính trong 40 ký tự đầu, ≤ 70 ký tự, có lý do để bấm (câu hỏi gốc của kênh), được nội dung chứng minh.
- **Hai dòng đầu mô tả** là dòng duy nhất người ta đọc (hiện trên "...thêm" và trong kết quả tìm): trả lời ý định tìm kiếm bằng đúng từ người ta gõ.
- Sau đó: Mục lục (`/yt-chapters`), **Nguồn tham khảo** (E-E-A-T, bắt buộc), Tư liệu hình ảnh (giấy phép).
- Thông tin có thể thay đổi (giá, visa, giờ mở cửa - kênh Đi Đúng Cách) ghi "tính đến <tháng/năm>".
- Mỗi thị trường viết bằng ngôn ngữ của nó; từ khóa kèm tên gốc/tiếng Anh của địa danh.

## Thẻ (tags)

Tín hiệu yếu. Chỉ dùng để phân biệt: tên tiếng Việt, tên gốc, tên tiếng Anh, cách viết khác, tên kênh. 10-15 thẻ là đủ. Không nhồi thẻ không liên quan, không nhồi tên kênh khác trong mạng.
Ví dụ (Trái Đất Kỳ Vĩ, vi): `vịnh hạ long, ha long bay, đá vôi karst, địa chất việt nam, unesco, trái đất kỳ vĩ`.

## Phép thử truy vấn

Trước khi giao, viết 3 truy vấn video này phải thắng (vd. "vịnh hạ long hình thành như thế nào", "how was ha long bay formed", "ハロン湾 でき方") và kiểm tra tiêu đề + 2 dòng đầu mô tả chứa từ của các truy vấn đó **ở đúng thị trường**. Không chứa thì vấn đề nằm ở tiêu đề, không phải mô tả.
Kiểm tra chống trùng: truy vấn không được trùng ý định với video của kênh khác về cùng địa danh.

## Cổng duyệt

Skill không đăng gì. Skill viết, chủ kênh tự đăng. Mỗi lần chạy kết thúc bằng khối để copy, và dòng cuối luôn là câu hỏi: **dùng luôn, hay sửa?**
