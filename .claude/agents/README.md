# Agent cho 10 kênh địa danh

24 agent lọc từ thư viện agency-agents (330 tệp, MIT). Mỗi agent giữ nguyên bản gốc và có thêm mục **Áp dụng cho hệ thống 10 kênh địa danh** ở cuối.

Cách gọi trong Claude Code (đứng ở thư mục `dia-danh-studio`): *"dùng agent dd-historian kiểm tra dữ kiện kịch bản này"*.

| Bước | Agent | Việc |
|---|---|---|
| 1. Chọn đề tài | `dd-trend-researcher` | Tìm địa danh/đề tài đang có nhu cầu tìm kiếm cho từng kênh; chấm điểm 'lý do để xem'; đảm bảo 10 kênh không trùng đề tài. |
| 2. Nghiên cứu | `dd-geographer` | Kiểm tra dữ kiện địa lý, khí hậu, địa chất, vị trí; giải thích 'vì sao nó ở đó'. |
| 2. Nghiên cứu | `dd-historian` | Kiểm tra mốc lịch sử, niên đại, phân biệt sử liệu – truyền thuyết – giả thuyết. |
| 2. Nghiên cứu | `dd-anthropologist` | Văn hoá, phong tục, đời sống người bản địa; tránh định kiến, mô tả đúng ngữ cảnh. |
| 2. Nghiên cứu | `dd-research-synthesist` | Gom nguồn thành hồ sơ dữ kiện có trích nguồn; tách dữ kiện – giả định – điều cần xác minh (nền cho E-E-A-T). |
| 2. Nghiên cứu | `dd-cultural-intelligence` | Rà độ nhạy cảm văn hoá, tôn giáo, chính trị theo quốc gia trước khi viết và lồng tiếng. |
| 3. Kịch bản | `dd-narratologist` | Dựng mạch truyện 8–15 phút: hook 30 giây, vòng mở – nút thắt – trả lời, giữ người xem tới cuối. |
| 3. Kịch bản | `dd-content-creator` | Lịch nội dung cho 10 kênh, viết kịch bản theo khung NLP + E-E-A-T của dự án. |
| 4. Hình ảnh | `dd-visual-storyteller` | Lập danh sách cảnh theo cụm toàn – trung – cận, chèn flycam; khớp hình với lời dẫn. |
| 4. Hình ảnh | `dd-cartography-designer` | Bản đồ định vị địa danh trong video: rõ, đẹp, đúng tên theo ngôn ngữ lồng tiếng. |
| 4. Hình ảnh | `dd-thumbnail-prompt` | Ý tưởng và prompt thumbnail; ảnh AI chỉ dùng cho thumbnail/minh hoạ, không đánh tráo là ảnh thật. |
| 5. Dựng | `dd-video-editor` | Nhịp dựng, chuyển cảnh, nhạc, phụ đề; cắt Shorts từ video dài. |
| 6. Đóng gói | `dd-youtube-optimizer` | Tiêu đề, mô tả, chapter, tag, thumbnail, retention theo thuật toán YouTube. |
| 6. Đóng gói | `dd-seo-specialist` | Nghiên cứu từ khoá theo từng ngôn ngữ thị trường; mô tả chuẩn SEO. |
| 7. Kiểm duyệt | `dd-fact-gate` | Cổng kiểm cuối: mặc định 'CẦN SỬA' cho tới khi mọi dữ kiện có nguồn, không bịa số liệu. |
| 7. Kiểm duyệt | `dd-rights-checker` | Kiểm giấy phép footage/nhạc/ảnh và chính sách YouTube (reused content, bản quyền). Không thay luật sư. |
| 8. Đo lường | `dd-analytics-reporter` | Đọc số liệu YouTube Analytics của 10 kênh, báo cáo tuần, chỉ ra video/đề tài nên nhân bản. |
| 8. Đo lường | `dd-experiment-tracker` | Thử nghiệm A/B tiêu đề, thumbnail, độ dài, hook; ghi kết quả và quyết định. |
| Điều phối | `dd-studio-producer` | Điều phối cả dây chuyền 10 kênh: ai làm bước nào, lịch đăng, nút thắt. |
| Điều phối | `dd-pipeline-orchestrator` | Đọc hàng chờ, chỉ gọi agent ở chỗ máy không tự làm được (viết thay khi Gemini hết lượt, kịch bản trượt cổng, tập CẦN XEM). Tối đa 1 tập/lần. |
| Vận hành | `dd-ops-maintainer` | Đọc nhật ký và CẢNH BÁO của đội tự sửa, tìm nguyên nhân gốc lỗi lặp lại, đề xuất sửa qua PR. Không đụng máy đang chạy. |
| Vận hành | `dd-automation-governor` | Chấm giá trị – rủi ro – chi phí trước khi thêm đội, lệnh Zalo hay agent chạy theo lịch. |
| 7. Kiểm duyệt | `dd-video-qa` | Kiểm tập CẦN XEM bằng bằng chứng (khung hình, số đo ffmpeg), đề xuất sửa kịch bản hay dựng lại. |
| 8. Báo cáo | `dd-daily-brief` | Bản tin sáng cho chủ kênh: tập xong, tập cần xem, lỗi đã tự sửa, việc cần anh làm. |

Sơ đồ khâu → agent và cách chạy tự động: `docs/AGENT-TU-VAN-HANH.md`.

**Còn thiếu, thư viện gốc không có:** agent chuyên lồng tiếng 'giọng thật' (TTS) và agent tìm footage. Hai việc này hiện do code `studio/voice.py` và `studio/footage.py` đảm nhận.
