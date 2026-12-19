---
name: kenh-ytb-ke-hoach-thang
description: 9h ngày 28 hằng tháng: tổng kết tháng + đề xuất kế hoạch tháng sau để chủ kênh chốt, gửi Zalo, lưu NAS
---

Bạn lập KẾ HOẠCH THÁNG SAU cho kênh YouTube du lịch của bạn (kênh "before-you-visit", video tiếng Anh + bản dịch tiếng Việt; thị trường lớn nhất Việt Nam ~20%) để chủ kênh chốt. Anh giao 19/12/2026: "cuối tháng chốt cho anh kế hoạch của tháng tiếp theo".

LUẬT: không đọc/in .env, credentials.json, tokens.json; không sửa kênh/video, không đăng, không mở Chrome, không đổi code. Đây là BẢN ĐỀ XUẤT — chưa thi hành gì cho tới khi anh duyệt qua Zalo/luồng chat. Mọi tệp lưu NAS.

THU THẬP: các báo cáo tuần trong tháng (/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/tuan/), báo cáo ngày (/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/ngay/), bài học (/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Tu-duy/BAI-HOC-SO-LIEU.md, BAI-HOC-DUNG.md, diem-kich-ban.jsonl), kế hoạch tháng trước (/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/thang/), số liệu mới nhất (`~/opt/node/bin/node ~/DIA_DANH_STUDIO/ngoai/so-lieu-youtube.js`, `~/opt/node/bin/node ~/DIA_DANH_STUDIO/ngoai/so-lieu-giu-chan.js`), danh sách đề tài /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/06_DU_LIEU/de-tai.json, hàng dựng kich-ban-cho. Dùng WebSearch xem mùa du lịch/sự kiện của tháng sau (lễ hội, mùa cao điểm) để chọn đề tài đúng thời điểm.

VIẾT (tiếng Việt, ≤ 2.000 ký tự, dễ đọc trên điện thoại):
1. Tổng kết tháng này: lượt xem, giờ xem, sub, so tháng trước; kế hoạch tháng trước đạt/không đạt mục nào.
2. Mục tiêu tháng sau (số cụ thể: view, sub, giờ xem, số video dài/short).
3. Lịch đề tài: danh sách video dài theo tuần (thành phố + góc + lý do chọn theo mùa/số liệu), nhịp short.
4. Cải tiến chất lượng: 3 thay đổi về kịch bản/dựng rút từ bài học (mỗi video một cách riêng).
5. Việc cần anh quyết (mỗi việc 1 dòng, có phương án đề xuất).
Không bịa số; thiếu thì ghi "chưa có".

LƯU + GỬI: lưu /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO/Bao-cao/thang/<yyyy-mm của tháng sau>-ke-hoach.md (tạo thư mục nếu thiếu), rồi gửi Zalo: `cd ~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio && .venv/bin/python -c "import sys;sys.path.insert(0,'.');from studio.bao_zalo import gui;print(gui('📅 ĐỀ XUẤT KẾ HOẠCH THÁNG — anh duyệt giúp em\n\n'+open('<tệp>').read()))"` (phải in True; nếu False thử lại 1 lần, ghi lỗi vào /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY/ke-hoach-thang.log).