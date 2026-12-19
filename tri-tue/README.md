# Trí tuệ nội dung tự học (`tritue`)

Học từ kết quả sản xuất của kênh địa danh (kịch bản đạt/bị loại, storyboard, đề tài, thông tin kênh) rồi viết ra
bài học ngắn cho đội viết. Chạy local, chỉ dùng thư viện chuẩn Python, không tốn token. Đặc tả ở `specs/001-*` và `specs/002-*`.

Nguồn gốc: xây trên máy media (spec 001, 002) tại NAS `SDD_SYSTEM/`, chuyển vào kho này ngày 19/12/2026.

## Chạy trên Mac mini

```bash
cd tri-tue
python3 -m tritue hoc          # đọc NAS (chỉ đọc), cập nhật kho ở /Volumes/NAS_DATA/SDD_SYSTEM/tri-tue-out
python3 -m tritue noi          # chép TU-DUY.md + gợi ý vào KENH_YTB_DIA_DANH/00_TRI_NAO/Tu-duy/
python3 -m tritue trang-thai   # xem phiên bản kho và các bài học
python3 -m tritue cham <kich-ban.json>
PYTHONPATH=.:tests python3 -m unittest discover -s tests -v
```

Đường dẫn lấy từ `tri-tue.json` (Mac). Không có tệp đó thì Windows dùng `Z:/KENH_YTB_DIA_DANH`, Mac dùng `/Volumes/NAS_DATA/KENH_YTB_DIA_DANH`.

## Nối với đội viết

`dia-danh-studio/studio/tri_tue.py` đọc `00_TRI_NAO/Tu-duy/goi-y-writer-<kênh>.txt` (không có thì `goi-y-writer.txt`),
cắt tối đa 1.500 ký tự và thêm vào lời nhắn viết kịch bản trong `tools/day_chuyen.py`. Đọc NAS có giới hạn 10 giây;
NAS treo, thiếu tệp hay lỗi thì đội viết chạy như cũ. Tắt hẳn bằng biến `TRI_TUE_TAT=1`.
Đội viết khởi động lại `day_chuyen.py` sau mỗi vòng, nên thay đổi có hiệu lực ở vòng kế tiếp, không cần ngắt.
