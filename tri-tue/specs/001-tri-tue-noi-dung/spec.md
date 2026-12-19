# Đặc tả Tính năng (Specification): Trí tuệ nội dung tự học cho video địa danh

- **Spec ID**: `001-tri-tue-noi-dung`
- **Trạng thái**: `specify`

## Bối cảnh & Vấn đề (Problem & Context)
Hệ thống 9 kênh YouTube địa danh chạy trên Mac mini: đội writer (Gemini miễn phí, rồi Ollama `qwen3:8b`) viết kịch bản JSON,
đội fetcher rà hình, đội builder dựng và ghi kết luận vào `05_DAU_RA/BAO-CAO.md`. Dữ liệu nằm trên NAS
`NAS_DATA/KENH_YTB_DIA_DANH` (ổ `Z:` trên máy Windows "media").

Hiện tại mỗi lần trượt cổng chỉ để lại một dòng `.LY-DO.txt` hoặc một dòng báo cáo; không có bước nào **học** từ các kết quả đó.
Writer viết lần sau vẫn mắc lại lỗi cũ (hình lệch lời, quá ngắn, trùng đề tài). Bài học chỉ được người ghi tay vào `Bai-hoc.md`.

Tính năng này xây một vòng **tự học chạy cục bộ, không tốn token**: đọc kết quả sản xuất (chỉ đọc), rút đặc trưng của từng kịch bản,
so kịch bản đạt với kịch bản trượt, tích lũy bài học có bằng chứng qua mỗi lần chạy, rồi xuất một sổ tay ngắn gọn cho writer và
một công cụ chấm điểm kịch bản mới trước khi vào hàng. Kèm theo, mã và tài liệu của hệ thống được dựng thành đồ thị tri thức bằng
Graphify để agent tra cứu theo đồ thị thay vì đọc nguyên tệp, giảm token mỗi lần làm việc.

## Yêu cầu Chức năng (Functional Requirements)
- **FR-001**: Hệ thống PHẢI thu thập kết quả sản xuất ở chế độ chỉ đọc từ thư mục dữ liệu kênh (mặc định `Z:/KENH_YTB_DIA_DANH`, đổi được qua cấu hình): kịch bản đã dựng (`06_DU_LIEU/kich-ban-da-dung/*.json`), kịch bản tạm dừng kèm lý do (`06_DU_LIEU/kich-ban-tam-dung/*.json` + `*.LY-DO.txt`) và các dòng kết luận trong `05_DAU_RA/BAO-CAO.md`.
- **FR-002**: Hệ thống PHẢI rút đặc trưng định lượng từ mỗi kịch bản JSON: số từ lời đọc, số câu (beat), tỉ lệ câu có cụm cảnh ≥ 3, tỉ lệ câu có truy vấn cảnh chứa tên địa danh, số dữ kiện có nguồn, có `why_watch`, độ dài tiêu đề, tiêu đề có con số, kênh, thị trường.
- **FR-003**: Hệ thống PHẢI gán nhãn kết quả cho mỗi kịch bản (`dat`, `can-xem`, `truot`, `trung`) và phân loại lý do trượt thành nhóm (`hinh-lech`, `qua-ngan`, `trung-de-tai`, `nhac`, `am-thanh`, `khac`) từ văn bản lý do và báo cáo; nhóm `am-thanh` (lỗi lúc dựng, không do kịch bản) không dùng để học đặc trưng kịch bản và không vào gợi ý writer.
- **FR-004**: Hệ thống PHẢI so sánh đặc trưng giữa nhóm đạt và nhóm trượt, sinh bài học dạng luật (đặc trưng, ngưỡng khuyến nghị, số bằng chứng, độ tin cậy) và lưu vào kho tri thức JSON có phiên bản; mỗi lần chạy hợp nhất bằng chứng mới vào kho cũ thay vì ghi đè, và ghi lịch sử thay đổi.
- **FR-005**: Hệ thống PHẢI xuất `SO-TAY-WRITER.md` (sổ tay cho người và agent) và `goi-y-writer.txt` (đoạn chèn vào prompt writer, giới hạn ngân sách ký tự cấu hình được, mặc định 1.200 ký tự) chỉ chứa các bài học có độ tin cậy đạt ngưỡng.
- **FR-006**: Hệ thống PHẢI chấm một kịch bản JSON mới theo kho tri thức, trả điểm 0–100, mức rủi ro (`thap`, `vua`, `cao`) và danh sách việc cần sửa, qua lệnh `cham`.
- **FR-007**: Hệ thống PHẢI cung cấp CLI `python -m tritue` với các lệnh `hoc` (chạy trọn vòng thu thập → học → xuất), `cham <tệp>`, `trang-thai`; lệnh `hoc` chạy lặp lại nhiều lần vẫn cho cùng kết quả khi dữ liệu không đổi (idempotent).
- **FR-008**: Hệ thống CÓ THỂ dùng Ollama (URL và model cấu hình được, mặc định tắt) để viết lại câu chữ các bài học cho tự nhiên hơn; khi Ollama tắt, không kết nối được hoặc quá giờ, hệ thống PHẢI dùng câu chữ tất định và vẫn hoàn thành.
- **FR-009**: Hệ thống PHẢI có lệnh `do-thi` dựng/cập nhật đồ thị tri thức Graphify (chỉ trích AST, không gọi LLM) cho mã và tài liệu của SDD_SYSTEM, và `AGENTS.md` PHẢI hướng dẫn agent tra `graphify-out/` (query/def/section) trước khi đọc nguyên tệp.

## Yêu cầu Phi chức năng (Non-Functional Requirements)
- **NFR-001**: Không bao giờ ghi, đổi tên hay xóa tệp trong thư mục dữ liệu kênh; mọi đầu ra nằm trong thư mục đầu ra cấu hình được (mặc định `SDD_SYSTEM/tri-tue-out/`).
- **NFR-002**: Chỉ dùng thư viện chuẩn Python ≥ 3.10; không gọi dịch vụ trả phí; mặc định không gọi mạng.
- **NFR-003**: Lệnh `hoc` trên dữ liệu hiện có (khoảng 100 kịch bản) chạy xong dưới 120 giây kể cả khi đọc qua ổ mạng.
- **NFR-004**: Tệp hỏng hoặc thiếu trường không làm dừng cả vòng; tệp lỗi được ghi vào nhật ký đầu ra và bỏ qua.

## Tiêu chí Nghiệm thu (Acceptance Criteria)
- **AC-001**: [FR-001] Given thư mục dữ liệu mẫu có 2 kịch bản đã dựng, 1 kịch bản tạm dừng có `.LY-DO.txt` và một `BAO-CAO.md`, When chạy thu thập, Then trả về đủ 3 bản ghi kịch bản, bản tạm dừng mang văn bản lý do, và các dòng báo cáo được đọc kèm kết luận.
- **AC-002**: [FR-002] Given một kịch bản JSON có 4 câu trong đó 2 câu có cụm 3 cảnh và 3 câu có truy vấn chứa tên địa danh, When rút đặc trưng, Then `ti_le_cum_3` = 0,5 và `ti_le_truy_van_co_ten` = 0,75 và số từ bằng tổng số từ lời đọc.
- **AC-003**: [FR-003] Given lý do "hình khớp lời 5%", lý do "Trùng: đã có video" và kết luận báo cáo "GỬI ĐƯỢC", When gán nhãn, Then lần lượt nhận `truot/hinh-lech`, `trung/trung-de-tai`, `dat`.
- **AC-004**: [FR-004] Given kho tri thức đã có một bài học với 3 bằng chứng, When chạy học trên dữ liệu có thêm 2 bằng chứng mới cho cùng đặc trưng, Then bài học còn một bản duy nhất với 5 bằng chứng, phiên bản kho tăng 1 và lịch sử có một dòng mới.
- **AC-005**: [FR-005] Given kho tri thức có bài học trên và dưới ngưỡng tin cậy, When xuất sổ tay, Then `goi-y-writer.txt` chỉ chứa bài học đạt ngưỡng và dài không quá ngân sách ký tự.
- **AC-006**: [FR-006] Given kho tri thức khuyến nghị tỉ lệ cụm 3 cảnh ≥ 0,8 và một kịch bản chỉ đạt 0,2, When chấm kịch bản, Then mức rủi ro không phải `thap` và danh sách việc cần sửa nhắc tới cụm cảnh.
- **AC-007**: [FR-007] Given cùng một thư mục dữ liệu, When chạy `hoc` hai lần liên tiếp, Then lần hai không thêm bằng chứng trùng và phiên bản kho không đổi.
- **AC-008**: [FR-008] Given Ollama được bật nhưng URL không kết nối được, When chạy học, Then vòng học vẫn hoàn thành với câu chữ tất định và nhật ký ghi lý do bỏ qua Ollama.
- **AC-009**: [FR-009] Given lệnh `do-thi` chạy ở chế độ thử (không có Graphify), When gọi, Then lệnh trả về câu lệnh `graphify update` sẽ chạy trên đúng thư mục gốc; và `AGENTS.md` có mục hướng dẫn tra `graphify-out/` trước.

## Trường hợp Biên & Xử lý Lỗi (Edge Cases)
- Kịch bản JSON hỏng hoặc thiếu `segments`: bỏ qua, ghi nhật ký (NFR-004).
- `.LY-DO.txt` có kịch bản tương ứng không còn: vẫn tính lý do nhưng không có đặc trưng.
- Nhóm đạt hoặc nhóm trượt rỗng: không sinh bài học so sánh, chỉ xuất thống kê và ghi rõ "chưa đủ dữ liệu".
- Ổ mạng chậm hoặc mất: lỗi đọc được bắt, báo rõ thư mục không truy cập được, không treo vô hạn.
- Kịch bản trùng tên ở nhiều thư mục (vừa tạm dừng vừa đã dựng): ưu tiên kết quả mới nhất theo tên tệp có dấu thời gian.

## Ngoài Phạm vi (Out of Scope)
- Không sửa mã, cấu hình hay tiến trình trên Mac mini; nối `goi-y-writer.txt` vào prompt writer là việc sau, cần anh duyệt.
- Không ghi vào NAS ngoài thư mục `SDD_SYSTEM` (kể cả `Bai-hoc.md`), không đăng YouTube, không đọc khóa API.
- Không lấy số liệu YouTube Analytics qua API (chưa có quyền truy cập); có thể bổ sung ở spec sau qua tệp CSV xuất từ YouTube Studio.
- Không tạo tác vụ lịch (Task Scheduler/launchd); chỉ đưa câu lệnh để anh tự bật.

## Câu hỏi Mở (Open Questions)
- Đã chốt theo mặc định an toàn (anh có thể đổi): tín hiệu học là kết quả cổng sản xuất (chưa có số liệu lượt xem); đầu ra ở `SDD_SYSTEM/tri-tue-out/`; Ollama mặc định tắt; Graphify chỉ trích AST, không tốn token.
