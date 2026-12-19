# voice.md – Giọng nói mạng 10 kênh YouTube Địa Danh Thế Giới

Bản 2, 15/12/2026. Nguồn: `dia-danh-studio/config/channels.yaml` (10 kênh), `dia-danh-studio/config/settings.yaml` (thị trường, giọng đọc), `dia-danh-studio/prompts/nlp_eeat_framework.md` (luật NLP + E-E-A-T). Mọi skill yt-* đọc file này trước khi viết; khi mâu thuẫn, ba file nguồn thắng.
Chỗ ghi [CHỜ CHỦ KÊNH] là chưa có dữ liệu thật, không được tự điền.

## Đang nói với ai

Mỗi kênh có khán giả riêng (trường `audience` trong `channels.yaml`), ví dụ:
- **Bí Ẩn Địa Danh:** 18-40 tuổi, thích chuyện bí ẩn nhưng ghét bịa đặt.
- **Công Trình Không Tưởng:** kỹ sư, sinh viên kỹ thuật, người mê kiến trúc.
- **Đi Đúng Cách:** người Việt 25-45 chuẩn bị đi nước ngoài, cần chi phí và thủ tục có nguồn.
- **Kinh Tế Địa Danh:** chủ doanh nghiệp SME, quản lý 28-55.

Người xem phải luôn biết **vì sao nên xem** (trường `why_watch`): nói lời hứa đó trong 15 giây đầu và giữ lời đến cuối.

## Chống trùng giữa 10 kênh

- Mỗi kênh chỉ trả lời **câu hỏi gốc** của mình và tránh mọi mục trong `must_not`.
- Cùng một địa danh (vd. Kim tự tháp Giza): Công Trình Không Tưởng kể cách xây; Bí Ẩn Địa Danh kể điều chưa giải thích được; Đi Đúng Cách kể chuẩn bị và chi phí. Không kênh nào kể lại phần của kênh khác.
- Địa danh kênh A đã dùng thì kênh B chờ `cooldown_days` (180 ngày); bộ đăng ký của studio tự chặn.
- Lời mời cuối video chỉ dẫn sang video **của chính kênh**.

## Cách nói theo thị trường

Mỗi video ra 3 bản (vi / en / ja), viết thẳng bằng ngôn ngữ đó, không dịch từng câu. Sự thật và nguồn giống nhau, chỉ đổi cách kể, đơn vị, phép so sánh.
- **Tiếng Việt:** gần gũi, trang trọng vừa phải. Gọi người xem là "bạn". Hệ mét, tiền quy đổi VND kèm đơn vị gốc.
- **Tiếng Anh (Mỹ):** nhịp nhanh, câu ngắn, hook trực diện. Đơn vị Mỹ trước, mét trong ngoặc; USD.
- **Tiếng Nhật:** giọng kể lịch sự です・ます, tiết chế lệnh ẩn. Hệ mét, JPY; so sánh với địa danh Nhật khi giúp dễ hình dung.
- Giọng đọc (nam/nữ, tốc độ, cao độ) theo trường `voice` của từng kênh; tên giọng cụ thể theo `settings.yaml > markets`.
- Viết cho tai: câu ≤ 25 từ, một câu một ý, số viết sao cho máy đọc đúng ("khoảng 4 nghìn 500 năm").
- Cụ thể: thay "rất cao", "rất lâu" bằng con số có nguồn + so sánh dễ hình dung ("cao bằng 40 tầng nhà").
- Bản ghi giọng chủ kênh để nhân bản (`dia-danh-studio/assets/voices/`): [CHỜ CHỦ KÊNH].

## Từ không dùng

- Câu dạo đầu: "Xin chào các bạn", "Hôm nay chúng ta cùng", "Chào mừng đến với kênh".
- Từ nhấn rỗng: "thực sự", "vô cùng", "cực kỳ", "siêu", "tuyệt vời", "đỉnh cao", "không thể tin nổi".
- Cấu trúc AI: "không phải X mà là Y", câu hỏi tu từ rồi tự trả lời, câu cụt kịch tính.
- "luôn", "mọi", "không bao giờ", "duy nhất", "nhất thế giới" khi không có nguồn.
- Dấu gạch ngang dài trong tiêu đề và mô tả.

## Không được nói (E-E-A-T)

- Trải nghiệm cá nhân bịa ra ("tôi đã đến", "khi tôi đứng ở đó"). Trải nghiệm chỉ đến từ lời kể có nguồn của du khách, nhà nghiên cứu, người dân.
- Con số, năm, tên riêng, kỷ lục không có trong `facts` kèm `source_url`.
- Giả thuyết hay truyền thuyết trình bày như sự thật: luôn gắn nhãn ĐÃ XÁC NHẬN / GIẢ THUYẾT / TRUYỀN THUYẾT.
- Giá, visa, giờ mở cửa mà không có "tính đến <tháng/năm của nguồn>".
- Lời khuyên pháp lý, đầu tư, y tế; bình luận chính trị theo phe; giễu cợt văn hóa.
- Tiêu đề/thumbnail hứa điều video không chứng minh.

## Định dạng kênh

- Video dài: 8-15 phút. Hook 0-15 giây, bối cảnh, thân 3-5 khối, đỉnh, kết 20-40 giây.
- Dựng theo **cụm cảnh**: Flycam/Toàn → Trung → Cận/Đặc tả, mỗi đoạn mới mở bằng flycam hoặc toàn; thêm cảnh đẹp (flycam, hoàng hôn, timelapse) ở chuyển đoạn và cao trào.
- Shorts: dọc 9:16, 30-50 giây, câu đầu là hook, 2 Short mỗi video (Cực Hạn Địa Cầu 3).
- Mô tả có Mục lục, Nguồn tham khảo, Tư liệu hình ảnh (giấy phép rõ).
- Tiết kiệm token Claude: ưu tiên chạy script Python của studio và của skill, chỉ đọc kết quả.
- Chủ kênh tự đăng video lên YouTube; skill và studio chỉ viết, dựng, không đăng.
