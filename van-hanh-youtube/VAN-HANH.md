# VẬN HÀNH 10 KÊNH ĐỊA DANH — bản đấu nối

15/12/2026 · Cửa vào của bộ vận hành. Mỗi phiên chỉ đọc tệp này, rồi mở đúng tệp ghi ở dòng việc đang làm.
Không đọc cả thư mục. Bản đồ toàn hệ: `BAN-DO-HE-THONG.md` ở gốc repo.

Ký hiệu đường dẫn (tính từ gốc repo): `DD/` = `dia-danh-studio/`, `SK/` = `.claude/skills/`,
`AG/` = `.claude/agents/`, `VH/` = `van-hanh-youtube/`.

## 1. Bốn lớp

| Lớp | Là gì | Nằm ở đâu | Tốn token Claude? |
|---|---|---|---|
| Luật kênh | 10 kênh: câu hỏi gốc, lý do để xem, việc cấm, giọng, thị trường | `DD/config/channels.yaml`, `DD/config/settings.yaml` | Chỉ khi nạp |
| Luật viết | Khung NLP + E-E-A-T, chống văn AI | `DD/prompts/nlp_eeat_framework.md`, `VH/stop-slop/` | Chỉ khi nạp |
| Máy dựng | Kịch bản, lồng tiếng vi/en/ja, cảnh toàn-trung-cận + flycam, dựng 8-15 phút + Shorts, gói đăng | `DD/studio/`, chạy bằng `DD/LAM-VIDEO-HOM-NAY.bat` | Có, qua khóa API trong `DD/.env`, không qua phiên chat |
| Phán đoán | 11 skill `yt-*` + 19 agent `dd-*` | `SK/yt-*/SKILL.md`, `AG/dd-*.md` | Có, chỉ gọi khi cần quyết định |

Khi hai nguồn nói khác nhau: `channels.yaml` > `nlp_eeat_framework.md` > agent `dd-*` > skill `yt-*` > phần còn lại.

## 2. Chuẩn của anh (mọi bước phải giữ)

1. Mỗi video có **lý do để xem** (`why_watch` của kênh), nói ra trong 30 giây đầu.
2. **NLP + E-E-A-T**: dữ kiện nào cũng có nguồn, tách xác nhận / giả thuyết / truyền thuyết, không bịa trải nghiệm.
3. **10 kênh không trùng**: mỗi kênh chỉ trả lời câu hỏi gốc của mình; địa danh kênh A đã dùng thì kênh B chờ 180 ngày (`DD/data/registry.json`, tạo ở lần chạy đầu).
4. **Lồng tiếng theo nước chiếu**: Việt Nam = vi, Mỹ = en, Nhật = ja (`settings.yaml > markets`).
5. **Cảnh theo cụm toàn → trung → cận**, có flycam.
6. Video dài **8-15 phút**, kèm Shorts 9:16.
7. **Chỉ anh bấm đăng.** Không skill, agent hay script nào tự đăng, tự trả lời bình luận.
8. **Ít token**: Python chạy trước, Claude chỉ đọc kết quả ngắn.

## 3. Dòng chảy một tuần

```
Thứ Hai: yt-plan ─► lịch tuần cho 10 kênh (1 lần/tuần)
   │
   ▼
dd-trend-researcher / yt-viral ─► chọn địa danh, chấm "lý do để xem", không trùng giữa 10 kênh
   │                               ghi hàng chờ: python -m studio add <kênh> ...
   ▼
DD/LAM-VIDEO-HOM-NAY.bat ─► scriptwriter ─► eeat_check ─► voice vi/en/ja
   │                        ─► footage toàn-trung-cận ─► assemble 8-15 phút + Shorts ─► package
   ▼
dd-fact-gate đọc KIEM-TRA.md ─► CẦN SỬA thì sửa, dựng lại
   │
   ▼
yt-package + yt-seo + yt-chapters ─► chỉnh DANG-BAI.txt
   │
   ▼
Chép sang D:\data cty\hoàn thành\<YYYY-MM-DD> ─► ANH ĐĂNG
   │
   ▼
Hằng tuần: yt-retention + dd-analytics-reporter ─► quay lại yt-plan     2 tuần/lần: yt-audit
```

Bước chép hiện làm tay (hoặc nhờ Claude chép): chép nguyên thư mục `DD/output/<kênh>/<ngày>_<địa-danh>/`
(có `vi/ en/ ja/`), giữ bản gốc. Mỗi thư mục thị trường đã có `DANG-BAI.txt` (tiêu đề, mô tả, thẻ).
Chỉ chép video có `_SAN-SANG-DANG.txt`.

## 4. Bảng nạp theo việc (chỉ mở tệp ở cột "Nạp")

| Việc | Nhịp | Nạp | Chạy trước (0 token) |
|---|---|---|---|
| Kế hoạch tuần | Thứ Hai | `SK/yt-plan/SKILL.md`, `DD/config/channels.yaml`, review tuần trước | `python -m studio queue all` |
| Chọn địa danh | Theo kế hoạch | `AG/dd-trend-researcher.md` hoặc `SK/yt-viral/SKILL.md` | `SK/yt-viral/swipe.py` xếp hạng video đối thủ |
| Thêm hàng chờ | Sau khi chọn | — | `python -m studio add <kênh> "<địa danh>" "<nước>" "<góc>"` |
| Dựng video | Hằng ngày | — | `DD/LAM-VIDEO-HOM-NAY.bat` hoặc `python -m studio make <kênh>` |
| Cổng sự thật | Mỗi video | `AG/dd-fact-gate.md` + `KIEM-TRA.md` của video | `DD/studio/eeat_check.py` (có sẵn trong dây chuyền) |
| Giấy phép cảnh/nhạc | Khi có nguồn lạ | `AG/dd-rights-checker.md` | — |
| Tiêu đề + chữ thumbnail | Trước khi chép | `SK/yt-package/SKILL.md` + `DANG-BAI.txt` | `SK/yt-package/title.py` |
| Mô tả, thẻ | Cùng lượt tiêu đề | `SK/yt-seo/SKILL.md` (bản en/ja: `AG/dd-seo-specialist.md`) | — |
| Chương | Mỗi video dài | `SK/yt-chapters/SKILL.md` + nháp chương | `SK/yt-chapters/chapters.py` |
| Giữ chân người xem | Hằng tuần | `SK/yt-retention/SKILL.md` + bảng tóm tắt | `SK/yt-retention/retention.py` đọc CSV |
| Báo cáo tuần 10 kênh | Hằng tuần | `AG/dd-analytics-reporter.md` + bảng tóm tắt | — |
| Kiểm toàn kênh | 2 tuần/lần | `SK/yt-audit/SKILL.md` | — |
| Nháp trả lời bình luận | Khi anh yêu cầu | `SK/yt-comment/SKILL.md` | — |

Ngoài luồng thường: `SK/yt-script`, `SK/yt-shorts` (máy dựng đã viết kịch bản, cắt Shorts) và `SK/yt-edit`
(ffmpeg dựng). Chỉ dùng khi sửa tay một video.

## 5. Bảy quy tắc tiết kiệm token

1. Một việc một phiên, xong thì đóng.
2. Vào phiên chỉ nói tên việc ở mục 4; phiên chỉ nạp đúng cột "Nạp".
3. Script chạy trước, Claude chỉ đọc kết quả. Không dán nguyên CSV hay nguyên phụ đề.
4. Gom lô: tiêu đề + mô tả + chương của cả ngày (10 kênh) trong một lượt; kế hoạch một lần mỗi tuần.
5. Việc theo mẫu (tiêu đề, mô tả, chương) dùng model rẻ; việc phán đoán (kế hoạch, cổng sự thật, đọc giữ chân) dùng model mạnh.
6. Việc máy làm được thì để `DD/studio/` làm.
7. Kết quả ghi ra tệp ngắn (kế hoạch tuần, review tuần). Phiên sau đọc tệp đó, không đọc lại lịch sử chat.

## 6. Dữ kiện – Giả định – Cần xác minh

Dữ kiện
- Máy dựng đã chạy thử trọn đường bằng dữ liệu giả lập (`python -m tests.test_offline` trong `DD/`).
- 11 skill `yt-*` ở `SK/`, 19 agent `dd-*` ở `AG/`.

Giả định
- Mỗi kênh × thị trường là một kênh YouTube riêng; chưa chốt (`DD/README.md` mục 6).
- Mức tiết kiệm ở mục 5 là nguyên tắc thiết kế, chưa đo bằng token thật.

Cần xác minh
- Các `SK/yt-*/SKILL.md` và `VH/youtube-agent-skill/voice.md` vẫn mang hồ sơ kênh cũ; cần viết lại `voice.md` cho 10 kênh trước khi dùng skill viết.
- Chưa có script tự chép `DD/output/` sang `D:\data cty\hoàn thành\<ngày>`.
- Ai xuất CSV "Audience retention" từ YouTube Studio hằng tuần cho 10 kênh.
- Chính sách "nội dung không xác thực" của YouTube có thể chặn kiếm tiền (`DD/README.md` mục 6).
