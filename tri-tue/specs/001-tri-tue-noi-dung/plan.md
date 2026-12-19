# Kế hoạch Kỹ thuật (Technical Plan): Trí tuệ nội dung tự học cho video địa danh

- **Spec ID**: `001-tri-tue-noi-dung`

## Tổng quan Kiến trúc (Architecture Overview)
Gói Python mới `tritue/` trong repo SDD_SYSTEM, chỉ dùng thư viện chuẩn (đúng hiến chương và NFR-002). Luồng một vòng `hoc`:

```text
Z:/KENH_YTB_DIA_DANH (chỉ đọc)
  └─ thu_thap  ──▶ BanGhi[] (kịch bản + lý do + dòng báo cáo)          FR-001
       └─ dac_trung ──▶ đặc trưng số cho từng kịch bản                FR-002
       └─ nhan      ──▶ nhãn kết quả + nhóm lý do                     FR-003
            └─ hoc  ──▶ so sánh nhóm đạt / nhóm xấu ─▶ kho tri thức  FR-004
                 └─ xuat ──▶ SO-TAY-WRITER.md, goi-y-writer.txt       FR-005
                      (ollama tùy chọn viết lại câu chữ)              FR-008
cham <kịch bản mới> ──▶ điểm, rủi ro, việc cần sửa                    FR-006
do-thi ──▶ graphify update <gốc repo> (AST, không LLM)                FR-009
```

- **Tự phát triển**: kho tri thức `tri-tue-out/kho-tri-thuc.json` được hợp nhất qua mỗi lần chạy. Bằng chứng là tập mã kịch bản
  (hợp nhất bằng phép hợp tập nên chạy lại không nhân đôi, AC-007). Ngưỡng và độ tin cậy được tính lại trên toàn bộ dữ liệu
  hiện có mỗi lần chạy; phiên bản chỉ tăng khi kho thật sự đổi, và mỗi lần đổi ghi một dòng `lich_su`.
- **Nhóm so sánh**: nhóm tốt = `dat`; nhóm xấu = `truot` và `can-xem`. Nhãn `trung` (trùng đề tài, lỗi xếp hàng chứ không phải
  chất lượng) và kịch bản tạm dừng không rõ lý do bị loại khỏi so sánh đặc trưng nhưng vẫn được đếm trong thống kê.
- **Luật đặc trưng**: với mỗi đặc trưng số, nếu trung vị nhóm tốt cao hơn nhóm xấu (cách biệt đủ lớn) thì khuyến nghị
  `>= phân vị 25% của nhóm tốt`; nếu thấp hơn thì `<= phân vị 75%` (đặc trưng có/không dùng ngưỡng 1 hoặc 0). Độ tin cậy =
  độ chính xác cân bằng (trung bình tỉ lệ đúng của từng nhóm) × hệ số cỡ mẫu `min(1, nhóm nhỏ hơn / 3)`. Bằng chứng = mã kịch bản
  được phân loại đúng. Nhóm xấu bỏ lỗi `am-thanh` (lỗi lúc dựng).
- **Luật lý do**: mỗi nhóm lý do trượt có lời khuyên cố định (ví dụ `hinh-lech` → mỗi câu một truy vấn cảnh nêu tên nơi và chủ thể
  cụ thể, cụm ≥ 3 cảnh). Độ tin cậy tăng theo số ca: `min(1, 0,5 + 0,1 × số ca)`. Chỉ tính ca có lý do rõ.
  Luật `am-thanh` có `cho_writer: false` nên chỉ hiện trong sổ tay, không vào gợi ý writer.
- **Chỉ đọc**: `thu_thap` chỉ mở tệp để đọc; mọi ghi đi qua `xuat`/`hoc` vào thư mục đầu ra, có kiểm tra đường dẫn đầu ra không nằm
  trong thư mục dữ liệu (NFR-001).
- **Token**: `goi-y-writer.txt` cắt theo ngân sách ký tự; Graphify cho agent tra đồ thị thay vì đọc nguyên mã.

## Mô hình Dữ liệu & Giao diện (Data Models & Contracts)
- `BanGhi` (dataclass): `ma` (tên tệp không đuôi, ví dụ `202612170455_big-alps`), `nguon` (`da-dung` | `tam-dung`),
  `kich_ban` (dict | None), `ly_do` (str), `ket_luan_bao_cao` (str), `thu_muc_tap` (str).
- Đặc trưng (dict): `so_tu`, `so_cau`, `ti_le_cum_3`, `ti_le_truy_van_co_ten`, `so_du_kien_co_nguon`, `co_why_watch`,
  `do_dai_tieu_de`, `tieu_de_co_so`, `kenh`, `thi_truong`.
- Nhãn: `(ket_qua, nhom_ly_do)` với `ket_qua ∈ {dat, can-xem, truot, trung}`, `nhom_ly_do ∈ {"", hinh-lech, qua-ngan, trung-de-tai, nhac, khac}`.
- Kho tri thức JSON:
  ```json
  {"phien_ban": 3, "cap_nhat": "ISO-8601",
   "bai_hoc": {"dac-trung:ti_le_cum_3": {"loai": "dac-trung", "dac_trung": "ti_le_cum_3", "huong": ">=",
       "nguong": 0.8, "do_tin_cay": 0.75, "bang_chung": ["202612..."], "loi_khuyen": "..."}},
   "thong_ke": {"dat": 30, "truot": 5, "can-xem": 2, "trung": 4, "ly_do": {"hinh-lech": 5}},
   "lich_su": [{"phien_ban": 3, "luc": "...", "thay_doi": ["..."]}]}
  ```
- Cấu hình (`tri-tue.json` ở gốc repo, tùy chọn; cờ CLI ghi đè): `du_lieu`, `dau_ra`, `nguong_tin_cay` (0.6),
  `ngan_sach_ky_tu` (1200), `ollama: {bat: false, url: "http://localhost:11434", model: "qwen3:8b", gioi_han_giay: 20}`.
- CLI: `python -m tritue [--du-lieu DIR] [--dau-ra DIR] {hoc | cham <tệp.json> [--json] | trang-thai | do-thi [--thu]}`.
  Mã thoát: 0 thành công, 2 lỗi đầu vào (thư mục/tệp không có).

## Bản đồ Thay đổi File (File Change Map)
- `tritue/__init__.py`, `tritue/__main__.py` — gói và điểm vào `python -m tritue` (`FR-007`)
- `tritue/cau_hinh.py` — đọc cấu hình, giá trị mặc định, kiểm đầu ra không nằm trong dữ liệu (`FR-007`, `NFR-001`)
- `tritue/thu_thap.py` — đọc kịch bản đã dựng, tạm dừng, lý do, BAO-CAO.md (`FR-001`)
- `tritue/dac_trung.py` — rút đặc trưng số từ kịch bản (`FR-002`)
- `tritue/nhan.py` — gán nhãn và phân nhóm lý do (`FR-003`)
- `tritue/hoc.py` — so sánh nhóm, sinh và hợp nhất bài học, phiên bản, lịch sử (`FR-004`)
- `tritue/xuat.py` — xuất sổ tay và đoạn gợi ý có ngân sách ký tự (`FR-005`)
- `tritue/cham.py` — chấm kịch bản mới (`FR-006`)
- `tritue/ollama.py` — gọi Ollama tùy chọn, có hạn giờ và phương án dự phòng (`FR-008`)
- `tritue/do_thi.py` — dựng lệnh và chạy `graphify update` (`FR-009`)
- `tritue/cli.py` — các lệnh `hoc`, `cham`, `trang-thai`, `do-thi` (`FR-007`)
- `.graphifyignore` — loại `.sdd/imported`, `skills/`, `tri-tue-out/`, tệp zip khỏi đồ thị (`FR-009`)
- `AGENTS.md`, `README.md` — mục "Tra đồ thị trước" và hướng dẫn dùng `tritue` (`FR-009`, `FR-007`)
- `pyproject.toml`, `.gitignore` — thêm gói `tritue*`, lệnh `tritue`, bỏ qua `tri-tue-out/`, `graphify-out/`
- `tests/test_tritue.py` — kiểm thử tự động (`AC-001` … `AC-009`)

## Chiến lược Kiểm thử (Test Strategy)
- Unit test bằng `unittest`, dữ liệu mẫu dựng trong thư mục tạm (không đụng NAS):
  - AC-001: dựng cây `06_DU_LIEU/...` + `BAO-CAO.md` mẫu, kiểm `thu_thap` trả 3 bản ghi, lý do và kết luận đúng.
  - AC-002: kịch bản 4 câu, kiểm `ti_le_cum_3` = 0.5, `ti_le_truy_van_co_ten` = 0.75, số từ.
  - AC-003: ba chuỗi lý do/kết luận → ba nhãn.
  - AC-004: kho có sẵn bài học 3 bằng chứng + dữ liệu thêm 2 → 5 bằng chứng, phiên bản +1, lịch sử +1.
  - AC-005: kho có bài học trên/dưới ngưỡng, ngân sách nhỏ → chỉ bài đạt ngưỡng, độ dài ≤ ngân sách.
  - AC-006: kho khuyến nghị cụm ≥ 0.8, kịch bản 0.2 → rủi ro khác `thap`, việc sửa nhắc cụm cảnh.
  - AC-007: chạy `hoc` hai lần → phiên bản không đổi.
  - AC-008: bật Ollama với URL cổng đóng → hoàn thành, nhật ký có lý do bỏ qua.
  - AC-009: `do-thi --thu` → in lệnh `graphify update <gốc>`; `AGENTS.md` có mục tra `graphify-out/`.
- Kiểm thật (không phải test tự động): chạy `python -m tritue hoc` trên `Z:/KENH_YTB_DIA_DANH`, đo thời gian (NFR-003),
  đọc sổ tay sinh ra; chạy `python -m tritue do-thi` và thử `graphify query`.
- Cổng cuối: `python -m unittest discover -s tests`, `sdd validate 001`, `sdd trace 001 --write --strict`, `sdd gate 001 --to verified`.
