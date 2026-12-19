# Danh sách Công việc (Implementation Tasks): Tư duy nội dung: tự học từ tìm kiếm, kịch bản và thông tin kênh

- **Spec ID**: `002-tu-duy-noi-dung`

## Phân rã Công việc (Task Breakdown)
- [ ] **TASK-101**: Thu thập chỉ-đọc đề tài, storyboard, kịch bản bị loại, nghiên cứu, hồ sơ kênh [FR-101] [AC-101]
- [ ] **TASK-102**: Luật ngưỡng chung và luật chọn đề tài từ số clip/cảnh có người [FR-102] [AC-102] [Depends: TASK-101]
- [ ] **TASK-103**: Luật storyboard PASS/FAIL và thống kê lỗi hay gặp [FR-103] [AC-103] [Depends: TASK-102]
- [ ] **TASK-104**: Phân nhóm lý do loại và luật định dạng [FR-104] [AC-104] [Depends: TASK-101]
- [ ] **TASK-105**: Hồ sơ kênh lưu trong kho, tăng phiên bản khi đổi [FR-105] [AC-105] [Depends: TASK-101]
- [ ] **TASK-106**: Xuất TU-DUY.md, gợi ý đề tài, gợi ý writer theo kênh [FR-106] [AC-106] [Depends: TASK-102, TASK-103, TASK-104, TASK-105]
- [ ] **TASK-107**: Lệnh noi và gộp nhánh tư duy vào vòng hoc [FR-107] [AC-107] [Depends: TASK-106]
- [ ] **TASK-108**: Test tự động AC-101..AC-107, chạy thật trên NAS đo thời gian [FR-101, FR-107] [AC-101, AC-107] [Depends: TASK-107]

## Lệnh Kiểm chứng (Verification Commands)
- `python -m unittest discover -s tests`
- `python -m sdd validate 002-tu-duy-noi-dung`
- `python -m sdd trace 002-tu-duy-noi-dung --strict`
