---
name: yt-edit
description: >-
  Turn a raw recording's transcript into an edit decision list - dead air,
  filler cues and retakes, with timecodes. Use for "edit this", "cut the
  dead space", "tighten this video", "I rambled", or any request to shorten
  footage from a transcript.
---

# yt-edit

> **Hệ thống 10 kênh địa danh thế giới:** trước khi chạy, đọc `dia-danh-studio/config/channels.yaml`
> (`tone`, `visual`, `voice` của kênh). Ưu tiên chạy script, không để Claude làm tay. Skill chỉ in danh sách cắt, chủ kênh tự đăng.

Danh sách cắt (EDL) từ bản ghi có mốc thời gian. Script in ra điểm cắt, anh tự áp vào phần mềm dựng.

```bash
python3 deadair.py dia-danh-studio/output/<kênh>/<ngày>_<địa-danh>/vi/subtitles.srt     # srt, vtt hoặc whisper json
python3 deadair.py giong-doc.srt --floor 0.35 --json
```

Dùng khi: giọng đọc do người thu (file `assets/voices/` hoặc lồng tiếng tay) có ngập ngừng, đọc lại; hoặc giọng máy
để khoảng lặng quá dài giữa các khối. Chưa có bản ghi thì tạo bằng `whisper` / `faster-whisper`. Không đoán mốc thời gian.

## Script tìm gì

- **DEAD** - khoảng lặng dài hơn ngưỡng, cắt ở GIỮA để hai bên còn hơi thở. Cắt sát lời làm giọng nghe hụt hơi.
- **FILLER** - đoạn chỉ có "ờ", "à", "kiểu như", "um", "basically".
- **REPEAT** - một câu đọc lại. So với đoạn có lời gần nhất, không phải đoạn liền trước, vì giữa hai lần đọc thường có một tiếng "ờ".

## Nhịp hình đi cùng nhịp lời

Sau khi cắt lời, kiểm phần hình theo chuẩn dựng của hệ thống (`studio/assemble.py` đã làm sẵn khi dựng tự động):

- Mỗi khối ý là một CỤM cảnh: flycam/toàn (~6 giây) → trung (~4 giây) → cận/đặc tả (~3 giây). Mở video và mở mỗi khối lớn bằng flycam.
- Không để một cảnh toàn tĩnh quá 8 giây; không lặp cùng một cảnh trong một video.
- Nhịp theo `tone` kênh: Cực Hạn cắt dồn nhanh, Bí Ẩn và Trái Đất để cảnh thở lâu hơn.
- Video dài sau khi cắt vẫn phải nằm trong **8-15 phút**. Dưới 8 phút thì báo, không độn.

## Script không làm gì

Nó không đụng vào file video, không có ý kiến về cảnh. Báo cắt 40% là 40% LỜI; nếu video có đoạn flycam dài không lời thì con số đó sai -
đối chiếu với video trước khi tin thời lượng ở cuối báo cáo.

## Cổng duyệt

Không có gì ở đây tự đăng. Skill viết, chủ kênh đăng. Mỗi lần chạy kết thúc bằng một khối để chép, dòng cuối luôn là câu hỏi:
**đăng luôn, hay sửa?**
