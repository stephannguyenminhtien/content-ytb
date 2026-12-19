# Danh sách Công việc (Implementation Tasks): Trí tuệ nội dung tự học cho video địa danh

- **Spec ID**: `001-tri-tue-noi-dung`

## Phân rã Công việc (Task Breakdown)
- [x] **TASK-001**: Tạo gói `tritue` (`__init__`, `__main__`, `cau_hinh`) với cấu hình mặc định và kiểm đầu ra nằm ngoài dữ liệu [FR-007] [AC-007]
- [x] **TASK-002**: Viết `thu_thap.py` đọc kịch bản đã dựng, tạm dừng, lý do, BAO-CAO.md ở chế độ chỉ đọc [FR-001] [AC-001] [Depends: TASK-001]
- [x] **TASK-003**: Viết `dac_trung.py` rút đặc trưng số từ kịch bản [FR-002] [AC-002] [Depends: TASK-001]
- [x] **TASK-004**: Viết `nhan.py` gán nhãn kết quả và nhóm lý do [FR-003] [AC-003] [Depends: TASK-002]
- [x] **TASK-005**: Viết `hoc.py` sinh, hợp nhất bài học, phiên bản và lịch sử [FR-004] [AC-004, AC-007] [Depends: TASK-003, TASK-004]
- [x] **TASK-006**: Viết `ollama.py` gọi Ollama tùy chọn có hạn giờ và dự phòng [FR-008] [AC-008] [Depends: TASK-001]
- [x] **TASK-007**: Viết `xuat.py` xuất sổ tay và gợi ý theo ngân sách ký tự [FR-005] [AC-005] [Depends: TASK-005, TASK-006]
- [x] **TASK-008**: Viết `cham.py` chấm kịch bản mới [FR-006] [AC-006] [Depends: TASK-005]
- [x] **TASK-009**: Viết `do_thi.py`, `.graphifyignore`, mục tra đồ thị trong `AGENTS.md` [FR-009] [AC-009] [Depends: TASK-001]
- [x] **TASK-010**: Viết `cli.py` nối các lệnh `hoc`, `cham`, `trang-thai`, `do-thi`; cập nhật `pyproject.toml`, `.gitignore`, `README.md` [FR-007] [AC-007] [Depends: TASK-007, TASK-008, TASK-009]
- [x] **TASK-011**: Viết `tests/test_tritue.py` bao phủ AC-001 đến AC-009 [FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009] [AC-001, AC-002, AC-003, AC-004, AC-005, AC-006, AC-007, AC-008, AC-009] [Depends: TASK-010]
- [x] **TASK-012**: Chạy thật `hoc` trên dữ liệu kênh và `do-thi` dựng đồ thị Graphify, ghi kết quả [FR-007, FR-009] [AC-007, AC-009] [Depends: TASK-011]

## Lệnh Kiểm chứng (Verification Commands)
- `python -m unittest discover -s tests`
- `python -m sdd validate 001-tri-tue-noi-dung --phase tasks`
- `python -m sdd trace 001-tri-tue-noi-dung --write --strict`
