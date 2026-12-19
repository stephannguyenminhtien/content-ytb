# Địa Danh Studio — bộ công cụ tự sản xuất video cho 10 kênh địa danh thế giới

Anh chỉ cần: chạy 1 lệnh → mở thư mục `output/` → đọc `KIEM-TRA.md` (5 phút) → đăng theo `DANG-BAI.txt`.

## 1. Bộ công cụ tự làm gì

| Bước | Việc tự động | Công cụ |
|---|---|---|
| 1. Ý tưởng | Lên danh sách chủ đề cho từng kênh, tự loại địa danh kênh khác đã dùng | Claude + `data/registry.json` |
| 2. Nghiên cứu | Tìm web, gom dữ kiện có nguồn, gắn nhãn xác nhận / giả thuyết / truyền thuyết | Claude + web search |
| 3. Kịch bản | Video dài 8-15 phút + Shorts. Viết riêng cho từng thị trường (Việt / Anh-Mỹ / Nhật) theo khung NLP + E-E-A-T | Claude, `prompts/nlp_eeat_framework.md` |
| 4. Tự kiểm | Chặn bịa trải nghiệm, dữ kiện không nguồn, thiếu kỹ thuật NLP, sai độ dài | `studio/eeat_check.py` (không tốn AI) |
| 5. Tìm cảnh | Tìm và tải cảnh theo CỤM: flycam/toàn → trung → cận/đặc tả, chèn cảnh đẹp | Pexels, Pixabay (video), Wikimedia Commons (ảnh CC) |
| 6. Lồng tiếng | Giọng thật theo nước chiếu: Việt Nam = tiếng Việt, Mỹ = tiếng Anh, Nhật = tiếng Nhật | VieNeu-TTS (Việt), Kokoro (Anh), Google Chirp 3 HD (Nhật); dự phòng edge-tts |
| 7. Dựng | Ghép cảnh theo nhịp, phụ đề, nhạc nền, chuẩn âm lượng YouTube; 16:9 + Shorts 9:16 | ffmpeg |
| 8. Gói đăng | Tiêu đề, tiêu đề dự phòng, mô tả có chương + nguồn + ghi công tư liệu, thẻ, ảnh bìa | `studio/package.py` |

## 2. Cài đặt (máy Windows, làm 1 lần)

1. Cài Python 3.11 trở lên: https://www.python.org/downloads/ (tick "Add Python to PATH").
2. Cài ffmpeg: mở PowerShell, chạy `winget install Gyan.FFmpeg`, đóng rồi mở lại PowerShell.
3. Trong thư mục này chạy: `CAI-DAT.bat` (cài thư viện).
4. Đổi tên `.env.example` thành `.env`, điền:
   - `ANTHROPIC_API_KEY` — tạo ở https://platform.claude.com (tài khoản Console, tính phí theo lượng dùng). Hoặc chạy `ant auth login` để đăng nhập bằng trình duyệt thay cho khóa.
   - `PEXELS_API_KEY` — miễn phí: https://www.pexels.com/api/
   - `PIXABAY_API_KEY` — miễn phí: https://pixabay.com/api/docs/
5. Nhạc nền: tải nhạc từ YouTube Audio Library (YouTube Studio → Thư viện âm thanh), bỏ vào `assets/music/<tâm trạng>/`
   (tên thư mục theo `music_mood` trong `config/channels.yaml`: mystery, epic, calm, dramatic, neutral, upbeat, world, energetic, warm, corporate).
6. (Tùy chọn) Phông chữ đẹp cho ảnh bìa: bỏ `Montserrat-ExtraBold.ttf` và `NotoSansJP-Bold.ttf` vào `assets/fonts/`.

### Cài giọng thật (khuyến nghị)

| Thị trường | Bộ giọng | Chạy ở đâu | Chi phí | Ghi chú |
|---|---|---|---|---|
| Việt Nam | [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) | Trên máy (CPU được, có GPU nhanh hơn) | Miễn phí, Apache-2.0 | Nhân bản giọng từ đoạn ghi 3-8 giây; chưa có đoạn ghi thì mỗi kênh tự lấy một giọng mẫu khác nhau |
| Mỹ (tiếng Anh) | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Trên máy | Miễn phí, Apache-2.0 | Giọng `af_heart` (nữ) được chấm hạng A; cần cài thêm espeak-ng |
| Nhật | [Google Chirp 3 HD](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd) | Đám mây Google | Trả phí theo ký tự | Kokoro tiếng Nhật chỉ hạng C nên không dùng mặc định |

1. Bấm đúp `CAI-GIONG-THAT.bat`.
2. Muốn dùng giọng của chính anh (tiếng Việt): ghi âm 5-8 giây, nói rõ, phòng yên tĩnh, lưu thành `assets/voices/default.wav`.
   Muốn mỗi kênh một giọng: đặt tên theo id kênh, ví dụ `assets/voices/bi-an.wav`.
3. Tiếng Nhật: thêm `GOOGLE_TTS_API_KEY` vào `.env` (bật Text-to-Speech API trong Google Cloud).
4. Đổi bộ giọng từng thị trường ở `config/settings.yaml` → `markets.<vi|en|ja>.engine`.
Nếu bộ giọng nào lỗi, hệ thống tự dùng tạm edge-tts để không dừng dây chuyền (có ghi trong log).

## 3. Lệnh dùng hằng ngày

```
python -m studio channels                 # xem 10 kênh
python -m studio plan all -n 10           # lên 10 chủ đề cho mỗi kênh (chạy 1 lần/tháng)
python -m studio queue all                # xem hàng chờ
python -m studio make bi-an               # làm 1 video kênh Bí Ẩn, đủ 3 thị trường
python -m studio make bi-an --markets vi  # chỉ bản tiếng Việt
python -m studio make all                 # mỗi kênh 1 video (10 video × 3 thị trường)
python -m studio add cong-trinh "Panama Canal" "Panama" "Hệ thống âu tàu nâng tàu 26 mét hoạt động ra sao"
```
Hoặc bấm đúp `LAM-VIDEO-HOM-NAY.bat` (mỗi kênh 1 video). Có thể đặt lịch bằng Task Scheduler của Windows.

## 4. Kết quả

```
output/<kênh>/<ngày>_<địa-danh>/
  vi/  en/  ja/
    video.mp4            video dài 16:9
    thumbnail.jpg        ảnh bìa 1280×720
    subtitles.srt        phụ đề (tải lên YouTube làm phụ đề CC)
    shorts/short_1.mp4   Shorts 9:16
    DANG-BAI.txt         tiêu đề, mô tả, thẻ, cài đặt khi đăng
    KIEM-TRA.md          bảng dữ kiện + nguồn để dò nhanh
    _SAN-SANG-DANG.txt   hoặc _CAN-XEM.txt / _CAN-SUA.txt
```

## 5. Hệ thống 10 kênh không trùng nội dung

Mỗi kênh có một **câu hỏi gốc** riêng (xem `config/channels.yaml`). Cùng một địa danh, mỗi kênh chỉ được trả lời câu hỏi của mình;
ngoài ra bộ đăng ký chặn một địa danh xuất hiện ở kênh thứ hai trong 180 ngày.

| Kênh | Câu hỏi gốc | Lý do người xem phải xem |
|---|---|---|
| Bí Ẩn Địa Danh | Điều gì chưa giải thích được, bằng chứng nói gì? | Biết nên tin gì: tách sự thật / giả thuyết / lời đồn |
| Công Trình Không Tưởng | Con người xây nó bằng cách nào? | Hiểu lời giải kỹ thuật bằng con số thật |
| Trái Đất Kỳ Vĩ | Thiên nhiên tạo ra nó thế nào? | Thấy hàng triệu năm địa chất sau một cảnh đẹp |
| Thành Phố Biến Mất | Vì sao thịnh rồi sụp? | Câu chuyện thịnh suy và bài học còn đúng hôm nay |
| Vì Sao Nó Ở Đó | Địa lý quyết định số phận nơi này ra sao? | Hiểu thế giới qua bản đồ |
| Đi Đúng Cách | Người Việt đến đây cần biết gì, tốn bao nhiêu? | Tiết kiệm tiền và thời gian, có nguồn chính thức |
| Người Bản Địa | Người ở đây sống, tin, ăn mừng thế nào? | Hiểu con người phía sau địa danh |
| Cực Hạn Địa Cầu | Nơi nào nhất thế giới, con số thật? | Kỷ lục kinh ngạc, mỗi con số có nguồn |
| Hương Vị Địa Danh | Món gì gắn với nơi này, vì sao ra đời ở đây? | Địa lý và lịch sử kể bằng vị giác |
| Kinh Tế Địa Danh | Nơi này kiếm tiền thế nào, SME học được gì? | Bài học kinh doanh có số liệu công khai |

## 6. Dữ kiện – Giả định – Cần xác minh

**Dữ kiện**
- Đã chạy thử trọn đường dựng (cảnh → giọng → phụ đề Việt/Nhật → nhạc → ảnh bìa → Shorts 9:16 → gói đăng) bằng dữ liệu giả lập: `python -m tests.test_offline`.
- Pexels và Pixabay cho dùng thương mại miễn phí; Wikimedia chỉ lấy ảnh giấy phép CC0 / Public Domain / CC BY / CC BY-SA, có ghi công tự động.

**Giả định / chưa chạy được ở máy chủ thử**
- Chưa gọi thật Claude API, Pexels, Pixabay, Wikimedia và giọng edge-tts (môi trường thử chặn mạng tới các dịch vụ này). Lần chạy đầu trên máy anh là lần chạy thật đầu tiên.
- VieNeu-TTS, Kokoro và Google Chirp 3 HD chưa chạy thử ở đây (môi trường thử không tải được mô hình); lần đầu chạy trên máy anh sẽ tải mô hình về.
- edge-tts (dự phòng) là thư viện không chính thức dùng dịch vụ đọc của Microsoft Edge; có thể ngừng hoạt động bất cứ lúc nào. Dự phòng: ElevenLabs (trả phí).
- Chi phí AI mỗi video phụ thuộc độ dài và số lượt tìm web; cần đo ở lần chạy đầu (log in ra số token mỗi bước).

**Cần xác minh / rủi ro chính sách YouTube**
- YouTube có chính sách "nội dung không xác thực" (inauthentic content, cập nhật 07/2025): kênh hàng loạt, rập khuôn, chỉ giọng AI trên cảnh kho có thể bị từ chối kiếm tiền.
  Bộ công cụ giảm rủi ro bằng nghiên cứu riêng từng video, góc nhìn riêng từng kênh, cụm cảnh và kịch bản khác nhau — nhưng **không bảo đảm** được duyệt kiếm tiền.
  Nên thêm yếu tố của người thật (giọng thật, bình luận, bản đồ tự làm) cho kênh quan trọng.
- Mỗi kênh × thị trường là một kênh YouTube riêng (hoặc dùng tính năng âm thanh đa ngôn ngữ nếu tài khoản có). Cần quyết định mô hình kênh.
- Kênh "Đi Đúng Cách": thông tin visa, giá phải kiểm lại trên trang chính thức trước khi đăng.
- Bước đọc `KIEM-TRA.md` 5 phút trước khi đăng là bắt buộc để giữ chữ "Trust" trong E-E-A-T.
