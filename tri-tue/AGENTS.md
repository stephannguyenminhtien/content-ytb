# Quy tắc Phát triển theo Đặc tả (Spec-Driven Development)

Repository này áp dụng **Spec-Driven Development (SDD)**. Tài liệu Spec là Nguồn Chân lý Duy nhất (SSOT).

## Quy trình Bắt buộc
1. Đọc `specs/constitution.md` trước khi thiết kế hoặc sửa mã nguồn.
2. Không viết code production cho tính năng mới khi chưa có `specs/<id>/spec.md`, `plan.md` và `tasks.md`.
3. Giải quyết toàn bộ `[NEEDS CLARIFICATION]` trong `spec.md` trước khi lập `plan.md` hoặc code.
4. Chạy `sdd validate` để kiểm tra tính đầy đủ của spec, ánh xạ FR -> AC -> TASK và vòng lặp phụ thuộc.
5. Gắn comment `@spec FR-xxx` và `@spec AC-xxx` vào mã nguồn triển khai và file test tương ứng.
6. Sau khi code xong, chạy test và `sdd trace` để đảm bảo 100% bao phủ yêu cầu và không bị lệch spec (spec drift).

## Tra đồ thị trước, đọc tệp sau (tiết kiệm token)
Repo có đồ thị tri thức Graphify ở `graphify-out/` (dựng bằng `python -m tritue do-thi`, chỉ trích AST, không tốn token).
Trước khi mở nguyên tệp để tìm hiểu mã:
1. Tìm chỗ định nghĩa / ai gọi: `graphify def <tên>`, `graphify callers <tên>`, `graphify outline <tệp>` (trả `file:line`, rẻ nhất).
2. Câu hỏi rộng ("luồng học đi qua những tệp nào"): `graphify query "<câu hỏi>" --budget 1500`.
3. Cần một mục tài liệu: `graphify section "<tiêu đề>"` thay vì đọc cả tệp Markdown.
4. Chỉ đọc đúng đoạn `file:line` mà đồ thị trả về. Sửa mã xong thì chạy lại `python -m tritue do-thi` để đồ thị khớp mã.

## Trí tuệ nội dung (`tritue`, spec 001)
- `python -m tritue hoc`: học từ kết quả sản xuất trên NAS `KENH_YTB_DIA_DANH` (chỉ đọc). Trên Mac mini, `tri-tue.json` đặt đầu ra ở `/Volumes/NAS_DATA/SDD_SYSTEM/tri-tue-out` (kho dùng chung với máy media).
- `python -m tritue noi`: chép TU-DUY.md và các tệp gợi ý vào `KENH_YTB_DIA_DANH/00_TRI_NAO/Tu-duy/`; đội viết (`dia-danh-studio/studio/tri_tue.py`) đọc từ đó mỗi lần viết kịch bản.
- Writer/agent viết kịch bản nên đọc `00_TRI_NAO/Tu-duy/goi-y-writer-<kênh>.txt` (hoặc `goi-y-writer.txt`) (ngắn, đã cắt theo ngân sách ký tự) thay vì đọc cả sổ tay.
- `python -m tritue cham <kịch-bản.json>`: chấm kịch bản trước khi đưa vào hàng.
