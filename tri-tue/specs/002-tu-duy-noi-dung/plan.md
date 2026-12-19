# Kế hoạch Kỹ thuật (Technical Plan): Tư duy nội dung: tự học từ tìm kiếm, kịch bản và thông tin kênh

- **Spec ID**: `002-tu-duy-noi-dung`

## Tổng quan Kiến trúc (Architecture Overview)
Mở rộng gói `tritue` của spec 001, vẫn chỉ dùng thư viện chuẩn Python, chạy local, không gọi LLM trả phí.
Một vòng `hoc` giờ chạy hai nhánh rồi gộp vào cùng một kho tri thức có phiên bản:

1. Nhánh kịch bản (spec 001, giữ nguyên): thu thập → đặc trưng → nhãn → bài học `dac-trung:*`, `ly-do:*`.
2. Nhánh tư duy (spec này): `nguon_mo_rong.thu_thap_mo_rong` đọc chỉ-đọc đề tài, storyboard, kịch bản bị loại,
   kích thước tài liệu nghiên cứu và hồ sơ kênh → `tu_duy.sinh_tu_duy` sinh bài học `de-tai:*`, `storyboard:*`,
   `dinh-dang:*` cùng hồ sơ từng kênh → `hoc.hop_nhat` gộp (bằng chứng hợp tập, phiên bản chỉ tăng khi đổi).
3. Xuất: `xuat` (spec 001) và `xuat_tu_duy` ghi `TU-DUY.md`, `goi-y-de-tai.txt`, `goi-y-writer-<kenh>.txt` vào
   `tri-tue-out/` (ngoài dữ liệu kênh).
4. Nối: lệnh riêng `noi` chép các tệp xuất (danh sách cố định) vào đúng `<du_lieu>/00_TRI_NAO/Tu-duy/`. Đây là chỗ
   ghi duy nhất vào NAS; `noi.kiem_dich` chặn mọi đích khác (NFR-101).

Tuân thủ hiến pháp: dữ liệu kênh chỉ đọc (trừ `00_TRI_NAO/Tu-duy/` qua `noi`), stdlib, tra Graphify trước khi đọc mã.

## Mô hình Dữ liệu & Giao diện (Data Models & Contracts)
- `KetQuaMoRong`: `de_tai: list[dict]`, `storyboard: list[dict]` (mỗi phần tử có `slug`, `status`, `fails`, `minutes`,
  `video_share`, `people_share`), `bi_loai: list[dict]` (`ma`, `ly_do`), `nghien_cuu: dict[noi -> {so_tep, so_byte}]`,
  `kenh: dict[ten -> {tien_to, phong_cach}]`, `loi: list[str]`.
- Luật ngưỡng chung `luat_nguong(khoa, nguon, tot, xau, mo_ta, cho_writer)`: `tot`, `xau` là danh sách `(ma, gia_tri)`;
  hướng theo trung vị, ngưỡng = phân vị 25 (hướng `>=`) hoặc 75 (hướng `<=`) của nhóm tốt; độ tin cậy = độ chính xác
  cân bằng × min(1, nhóm nhỏ / 3), giống spec 001.
- Bài học mới có thêm trường `nguon` (`de-tai`/`storyboard`/`bi-loai`) và `cho_de_tai` (true cho `de-tai:*`).
  `de-tai:*` có `cho_writer` false. `cham` chỉ dùng `loai == dac-trung` nên không bị ảnh hưởng.
- Nhóm đề tài: tốt = `da-viet`, `da-co-tap`; xấu = `fail-storyboard`, `thieu-canh`; chỉ đề tài có `canh`.
- Nhóm lý do loại: `thieu-ban-viet` (vi_script / tiếng Việt), `thieu-meta` (thiếu thông tin meta), `qua-ngan` (ngắn quá),
  `json-loi` (json), `trung`, `khac`; luật `dinh-dang:<nhom>` độ tin cậy min(1, 0,5 + 0,1 × số ca).
- Hồ sơ kênh `kho["ho_so_kenh"][kenh]`: `tien_to`, `phong_cach`, `de_tai` (đếm theo trạng thái), `storyboard_pass`,
  `storyboard_tong`, `ti_le_pass`, `phut_tb`, `goc_viet_duoc` (≤ 5 angle), `noi_da_lam` (đã sắp xếp).
  Storyboard gán kênh theo tiền tố slug trước dấu `-`; không khớp thì vào `khac`.
- `hop_nhat(kho, bai_hoc, thong_ke, luc=None, ho_so_kenh=None)`: hồ sơ đổi thì ghi "cập nhật hồ sơ <kenh>" và tăng phiên bản.
- CLI: `python -m tritue noi [--thu]` in danh sách tệp đã chép.

## Bản đồ Thay đổi File (File Change Map)
- `tritue/nguon_mo_rong.py` — Thu thập chỉ-đọc nguồn mở rộng (`FR-101`, `NFR-101`)
- `tritue/tu_duy.py` — Luật đề tài, storyboard, định dạng; hồ sơ kênh (`FR-102`, `FR-103`, `FR-104`, `FR-105`)
- `tritue/hoc.py` — `hop_nhat` nhận thêm hồ sơ kênh (`FR-105`)
- `tritue/xuat_tu_duy.py` — `TU-DUY.md`, `goi-y-de-tai.txt`, `goi-y-writer-<kenh>.txt` (`FR-106`)
- `tritue/noi.py` — Chép tệp xuất vào `00_TRI_NAO/Tu-duy/`, chặn đích khác (`FR-107`, `NFR-101`)
- `tritue/cli.py` — `hoc` chạy cả hai nhánh; lệnh `noi` (`FR-107`, `NFR-102`)
- `tests/test_tu_duy.py` — Kiểm thử `AC-101`..`AC-107`

## Chiến lược Kiểm thử (Test Strategy)
Mỗi AC một lớp test trong `tests/test_tu_duy.py`, dữ liệu mẫu dựng trong thư mục tạm (không chạm NAS):
- AC-101: dựng đủ 5 nguồn, kiểm số lượng; xoá `de-tai.json` vẫn chạy.
- AC-102/103/104: gọi thẳng hàm sinh luật với mẫu nhỏ, kiểm hướng, khoảng ngưỡng, bằng chứng, thống kê lỗi.
- AC-105: hồ sơ `worth-it`; chạy `hop_nhat` hai lần, lần hai không tăng phiên bản.
- AC-106: xuất từ kho có đủ ba nguồn; kiểm ba mục và ngân sách ký tự.
- AC-107: chạy `chay_hoc` rồi `noi` trên dữ liệu mẫu; chụp danh sách tệp trước/sau, chỉ `00_TRI_NAO/Tu-duy/*` mới xuất hiện;
  `kiem_dich` ném lỗi với đích ngoài.
Chạy thật trên NAS để đo NFR-102 (< 120 giây) và kiểm idempotent (lần hai không đổi phiên bản).
