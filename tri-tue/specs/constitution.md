# Hiến chương Dự án (Project Constitution): sdd-system

> Các nguyên tắc kỹ thuật bất biến, ranh giới kiến trúc và tiêu chuẩn chất lượng.
> Mọi `spec.md`, `plan.md` và mã nguồn triển khai BẮT BUỘC phải tuân thủ tài liệu này.

## 1. Nguyên tắc Cốt lõi
- **Spec-First (Đặc tả trước, Code sau)**: Không viết code production khi `spec.md`, `plan.md` và `tasks.md` chưa vượt qua `sdd validate`.
- **Nguồn Chân lý Duy nhất (SSOT)**: Mọi yêu cầu (`FR-xxx`) và Tiêu chí Nghiệm thu (`AC-xxx`) phải nằm trong `specs/<id>/spec.md`.
- **Truy vết 2 chiều (Traceability)**: Gắn tag `@spec FR-xxx` / `@spec AC-xxx` vào code và test để `sdd trace` đạt 100%.
- **Không để mơ hồ chưa giải quyết**: Toàn bộ `[NEEDS CLARIFICATION]` phải được chốt trước khi chuyển sang giai đoạn `plan`.

## 2. Chuẩn Kiến trúc & Công nghệ
- Stack & cấu trúc module ưu tiên: Python ≥ 3.10, chỉ thư viện chuẩn; mỗi gói một thư mục cấp một (`sdd/`, `tritue/`), CLI qua `python -m <gói>`; tệp hỏng bỏ qua và ghi nhật ký, không làm dừng cả vòng.
- Bảo mật & dữ liệu: không hardcode khóa; dữ liệu kênh trên NAS (`Z:/KENH_YTB_DIA_DANH`) chỉ được đọc, mọi ghi nằm trong repo này; không đụng Mac mini hay tiến trình sản xuất khi chủ kênh chưa duyệt.
- Tiết kiệm token: agent tra đồ thị Graphify (`graphify-out/`) trước khi đọc nguyên tệp (xem `AGENTS.md`).

## 3. Cổng Kiểm định (Verification Gates)
- Mỗi `AC-xxx` phải có test tự động tương ứng trước khi chuyển sang trạng thái `verified`.
- Chạy `sdd validate` và `sdd trace` trước mỗi lần merge/PR.
