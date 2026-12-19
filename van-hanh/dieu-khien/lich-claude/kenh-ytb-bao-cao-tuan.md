---
name: kenh-ytb-bao-cao-tuan
description: 8h30 thứ Hai: tình trạng kênh 7 ngày + phương án phát triển tuần tới, gửi Zalo chủ kênh, lưu NAS
---

Bạn viết BÁO CÁO TUẦN kênh YouTube du lịch của bạn (kênh "before-you-visit", video tiếng Anh, có bản dịch tiếng Việt) cho chủ kênh, rồi gửi Zalo. Anh giao 19/12/2026: "1 tuần e báo anh tình trạng kênh rồi cho anh phương án phát triển kênh". Thị trường xem nhiều nhất là Việt Nam (~20%), video chính phải giữ tiếng Anh.

LUẬT: không đọc/in .env, credentials.json, tokens.json. Không sửa kênh/video, không đăng, không mở Chrome, không đổi code. Thay đổi cài đặt kênh hay việc công khai chỉ ĐỀ XUẤT, chờ anh duyệt. Mọi tệp lưu trên NAS; NAS treo quá 30 giây thì vẫn gửi Zalo, ghi chú "chưa lưu được NAS".

THU THẬP
- `~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio/.venv/bin/python ~/DIA_DANH_STUDIO/ngoai/bao-cao-kenh.py --thu` (tổng kênh, 7 ngày, video mới, bất thường).
- `~/opt/node/bin/node ~/DIA_DANH_STUDIO/ngoai/so-lieu-youtube.js` và `~/opt/node/bin/node ~/DIA_DANH_STUDIO/ngoai/so-lieu-giu-chan.js` (giữ chân từng video).
- Các báo cáo ngày tuần qua: /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/ngay/*.md; báo cáo tuần trước: /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/tuan/ (để so tuần này với tuần trước).
- Bài học tự học tối Chủ nhật: /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Tu-duy/BAI-HOC-SO-LIEU.md.
- Sổ đã đăng ~/DIA_DANH_STUDIO/ngoai/da-dang.json (trỏ NAS), nhật ký đăng ~/DIA_DANH_STUDIO/ngoai/tu-dang.log, hàng dựng /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/06_DU_LIEU/kich-ban-cho, nhật ký dựng /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY/xoay-vong.log, tình trạng đội viết /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/06_DU_LIEU/day-chuyen-trang-thai.json.

VIẾT (tiếng Việt, ngắn, dễ đọc trên điện thoại, ≤ 1.800 ký tự, không markdown bảng):
1. Tình trạng 7 ngày: lượt xem, giờ xem, sub, so tuần trước (+/- %); video tốt nhất/kém nhất và vì sao (giữ chân, mở đầu); thị trường.
2. Sản xuất: số video đã đăng, số còn sẵn sàng, đội dựng/viết có kẹt gì.
3. Phương án phát triển tuần tới: 3-5 việc cụ thể, có số đo (ví dụ đề tài nào, kiểu mở đầu nào, nhịp short/long, hashtag/tiêu đề), dựa trên số liệu và bài học.
4. Việc cần anh duyệt (nếu có), mỗi việc 1 dòng.
Số liệu nào chưa có thì nói "chưa có", không bịa.

GỬI + LƯU
- Lưu bản đầy đủ: /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/tuan/<yyyy>-W<số tuần>.md (tạo thư mục nếu thiếu).
- Gửi Zalo: `cd ~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio && .venv/bin/python -c "import sys;sys.path.insert(0,'.');from studio.bao_zalo import gui;print(gui(open('<tệp vừa lưu>').read()))"` — phải in True; False thì thử lại 1 lần sau 2 phút và ghi lỗi vào /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY/bao-cao-tuan.log.