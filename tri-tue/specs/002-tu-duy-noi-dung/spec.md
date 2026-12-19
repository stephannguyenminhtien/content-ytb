# Đặc tả Tính năng (Specification): Tư duy nội dung: tự học từ tìm kiếm, kịch bản và thông tin kênh

- **Spec ID**: `002-tu-duy-noi-dung`
- **Trạng thái**: `specify`

> Mã yêu cầu của spec này đánh số từ 101 để không trùng với spec 001 khi truy vết `@spec`.

## Bối cảnh & Vấn đề (Problem & Context)
Spec 001 đã có vòng tự học từ kết quả cổng của kịch bản đã dựng/tạm dừng. Chủ kênh yêu cầu (19/12) mở rộng: hệ thống phải tự học
**từ những lần tìm kiếm ý tưởng và nội dung, từ mọi kịch bản đã viết ra, và từ hệ thống thông tin của kênh**, rồi phát triển thành
**tư duy**: không chỉ là danh sách luật rời mà là một bản tư duy có cấu trúc (nguyên tắc có bằng chứng, hồ sơ từng kênh, cách chọn
đề tài) để đội viết và đội chọn đề tài dùng trực tiếp. Đồng thời anh đồng ý **nối kết quả vào hệ thống**: đặt tệp gợi ý ở chỗ cố định
trên NAS để writer trên Mac mini đọc.

Nguồn dữ liệu trên NAS `KENH_YTB_DIA_DANH`:
- Tìm đề tài và cảnh: `06_DU_LIEU/de-tai.json` (đề tài, số clip/cảnh có người tìm được, trạng thái), `06_DU_LIEU/storyboard/<slug>/storyboard.json`
  (kết quả rà hình: PASS/FAIL, phút dự kiến, tỉ lệ câu có video, tỉ lệ cảnh có người, lỗi), `06_DU_LIEU/nghien-cuu/<nơi>/*.txt` (tài liệu nghiên cứu).
- Kịch bản đã viết: các nguồn của spec 001 và kịch bản bị loại `06_DU_LIEU/kich-ban-nap/bi-loai/*.json` + `*.LY-DO.txt`.
- Thông tin kênh: `00_TRI_NAO/Kenh/*.md` (tiền tố, phong cách từng kênh).

## Yêu cầu Chức năng (Functional Requirements)
- **FR-101**: Hệ thống PHẢI đọc (chỉ đọc) `de-tai.json`, toàn bộ `storyboard/*/storyboard.json`, kịch bản bị loại kèm lý do trong `kich-ban-nap/bi-loai/`, thống kê kích thước tài liệu `nghien-cuu/<nơi>/` và hồ sơ kênh `00_TRI_NAO/Kenh/*.md`; nguồn nào thiếu thì bỏ qua và ghi nhật ký.
- **FR-102**: Hệ thống PHẢI học từ lần tìm đề tài: so số clip và số clip có người của đề tài viết được với đề tài trượt cảnh (`fail-storyboard`, `thieu-canh`), sinh luật chọn đề tài (ngưỡng tối thiểu) có độ tin cậy và bằng chứng.
- **FR-103**: Hệ thống PHẢI học từ storyboard: so phút dự kiến, tỉ lệ câu có video, tỉ lệ cảnh có người giữa storyboard PASS và FAIL, sinh luật; và đếm các lỗi storyboard hay gặp nhất.
- **FR-104**: Hệ thống PHẢI học từ kịch bản bị loại: phân nhóm lý do loại (`thieu-meta`, `thieu-ban-viet`, `qua-ngan`, `json-loi`, `trung`, `khac`) và sinh luật định dạng cho writer.
- **FR-105**: Hệ thống PHẢI dựng hồ sơ từng kênh: phong cách và tiền tố (từ `00_TRI_NAO/Kenh`), số đề tài theo trạng thái, tỉ lệ storyboard PASS, phút trung bình, các góc (angle) đã viết được, các nơi đã làm (để tránh trùng); hồ sơ được lưu trong kho tri thức và đổi thì tăng phiên bản như bài học.
- **FR-106**: Hệ thống PHẢI xuất `TU-DUY.md` gồm: nguyên tắc (mọi luật đạt ngưỡng từ mọi nguồn, xếp theo độ tin cậy, có số bằng chứng và nguồn), hồ sơ từng kênh, và cách chọn đề tài; cùng `goi-y-de-tai.txt` (cho đội chọn đề tài) và `goi-y-writer-<kenh>.txt` (gợi ý chung cộng dòng riêng của kênh), tất cả theo ngân sách ký tự.
- **FR-107**: Hệ thống PHẢI có lệnh `nối` (`python -m tritue noi`) chép `TU-DUY.md`, `goi-y-writer.txt`, `goi-y-writer-<kenh>.txt`, `goi-y-de-tai.txt` vào đúng một thư mục trên NAS là `00_TRI_NAO/Tu-duy/` để hệ thống trên Mac mini đọc; ngoài thư mục này không ghi gì vào dữ liệu kênh. Lệnh `hoc` chạy cả nguồn của spec 001 và spec này trong một vòng.

## Yêu cầu Phi chức năng (Non-Functional Requirements)
- **NFR-101**: Ghi vào NAS chỉ ở `00_TRI_NAO/Tu-duy/` và chỉ qua lệnh `noi`; mọi đường ghi khác vào dữ liệu kênh bị chặn bằng kiểm tra đường dẫn. Không đọc nội dung tệp nghiên cứu (chỉ kích thước) để vòng học nhanh.
- **NFR-102**: Vòng `hoc` đầy đủ trên dữ liệu hiện có xong dưới 120 giây qua ổ mạng; vẫn idempotent như spec 001.

## Tiêu chí Nghiệm thu (Acceptance Criteria)
- **AC-101**: [FR-101] Given thư mục mẫu có `de-tai.json` 3 đề tài, 2 storyboard, 1 kịch bản bị loại có lý do, 1 thư mục nghiên cứu 2 tệp và 1 hồ sơ kênh, When thu thập mở rộng, Then trả đủ 3 đề tài, 2 storyboard, 1 lý do loại, thống kê nghiên cứu 2 tệp, và hồ sơ kênh có tiền tố đúng; thiếu `de-tai.json` thì không lỗi.
- **AC-102**: [FR-102] Given đề tài viết được có 40 và 50 clip, đề tài trượt cảnh có 10 clip, When học từ đề tài, Then có luật `de-tai:clips` hướng `>=` với ngưỡng nằm giữa 10 và 50 và bằng chứng gồm cả đề tài trượt.
- **AC-103**: [FR-103] Given storyboard PASS có tỉ lệ cảnh có người 0,65 và storyboard FAIL 0,2 kèm lỗi "people share low", When học từ storyboard, Then có luật `storyboard:people_share` hướng `>=` và thống kê lỗi hay gặp chứa lỗi đó.
- **AC-104**: [FR-104] Given lý do loại "thiếu thông tin meta: out" và "thiếu bản tiếng Việt (meta.vi_script)", When phân nhóm, Then nhận `thieu-meta` và `thieu-ban-viet` và có luật `dinh-dang:thieu-meta`.
- **AC-105**: [FR-105] Given đề tài của kênh `worth-it` (tiền tố `wi`) gồm 1 đã viết và 1 trượt cảnh, cùng storyboard `wi-x-en` PASS, When dựng hồ sơ, Then hồ sơ `worth-it` có phong cách từ tệp kênh, đếm trạng thái đúng và tỉ lệ storyboard PASS = 1,0; chạy lại trên cùng dữ liệu không tăng phiên bản.
- **AC-106**: [FR-106] Given kho có luật từ cả ba nguồn và hồ sơ kênh, When xuất, Then `TU-DUY.md` có đủ ba mục (nguyên tắc, hồ sơ kênh, chọn đề tài), `goi-y-de-tai.txt` chứa luật `de-tai:*`, và mỗi `goi-y-writer-<kenh>.txt` không vượt ngân sách.
- **AC-107**: [FR-107] Given đã học xong, When chạy `noi`, Then các tệp xuất xuất hiện trong `00_TRI_NAO/Tu-duy/` của dữ liệu mẫu và không tệp nào khác trong dữ liệu bị tạo hay đổi.

## Trường hợp Biên & Xử lý Lỗi (Edge Cases)
- `storyboard.json` hỏng hoặc thiếu `status`: bỏ qua, ghi nhật ký.
- Đề tài không có mục `canh` (chưa tìm cảnh): không dùng cho luật đề tài nhưng vẫn tính vào hồ sơ kênh.
- Slug storyboard không khớp tiền tố kênh nào: tính vào nhóm `khac`.
- Thư mục `00_TRI_NAO/Tu-duy/` chưa có: lệnh `noi` tạo nó (đây là chỗ ghi duy nhất được phép).

## Ngoài Phạm vi (Out of Scope)
- Không sửa mã trên Mac mini từ máy này; việc writer đọc `00_TRI_NAO/Tu-duy/` do phiên chạy trên Mac mini làm, không ngắt đội đang chạy.
- Không gọi LLM trả phí; không đọc khóa; không đăng YouTube; không số liệu YouTube Analytics.

## Câu hỏi Mở (Open Questions)
- Đã chốt: chủ kênh đồng ý nối vào hệ thống (19/12); nơi nối là `00_TRI_NAO/Tu-duy/` trên NAS vì Mac mini đọc thẳng NAS. Thư mục chính thức để commit mã: anh chọn repo trên Mac mini `~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb` (19/12); việc chép và commit do phiên chạy trên Mac mini làm, không ảnh hưởng thiết kế.
