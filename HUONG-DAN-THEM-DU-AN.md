# Thêm một dự án mới vào lõi content-ytb

## Nạp khoá (bắt buộc trước khi dùng)

Repo không kèm khoá, nội dung hay bộ nhớ của ai. Mọi công cụ (Python và Node) đi qua **cổng khoá**: chưa nạp đủ thì
dừng ngay và in đúng thứ còn thiếu. Luật nằm ở `KHOA-BAT-BUOC.json`, không có chế độ bỏ qua.

1. `cp dia-danh-studio/.env.example dia-danh-studio/.env`, điền khoá của bạn:
   - máy viết: `ANTHROPIC_API_KEY` hoặc `GEMINI_API_KEY`
   - kho cảnh: `PEXELS_API_KEY` hoặc `PIXABAY_API_KEY`
   - bot điều khiển: `ZALO_BOT_TOKEN`
2. Tạo ứng dụng YouTube (Google Cloud, bật YouTube Data API v3 + YouTube Analytics API), đặt
   `van-hanh/dieu-khien/youtube-automation-agent/config/credentials.json` và `tokens.json` (mục `"youtube"`) của kênh bạn.
3. Kiểm: `cd dia-danh-studio && python -m studio.kiem_khoa` phải in `✅ Đủ khoá.`

Kịch bản, đề tài, nhạc, bộ nhớ và số liệu là của từng dự án: tự tạo ở `dia-danh-studio/samples/`,
`van-hanh/tri-nao-bo-nho/` và thư mục dữ liệu riêng của bạn.

## Sơ đồ

```
content-ytb/                         ← MỘT thư mục, dùng chung cho mọi dự án
├── dia-danh-studio/                 LÕI MÁY (Python)
│   ├── studio/                      dựng hình, lồng tiếng, hiệu ứng, chấm kịch bản, tri_tue (đọc bài học)
│   ├── tools/                       các đội chạy nền: viết (day_chuyen), dựng (xoay_vong → dung_v6),
│   │                                canh_gac, bot_zalo (lệnh + cờ dừng), tu_sua, tai_canh, theo_doi
│   └── config/
│       ├── settings.yaml            chung: khung hình, fps, nhạc nền bật/tắt, phông
│       ├── du-an.yaml               ★ RIÊNG DỰ ÁN: tên, ổ NAS, thư mục dữ liệu, ngưỡng chất lượng
│       ├── channels.yaml            ★ RIÊNG DỰ ÁN: danh sách kênh, giọng, câu hỏi gốc từng kênh
│       └── cay-thu-muc.yaml, quy-tac.yaml   cây thư mục bắt buộc + luật kiểm tự động
├── tri-tue/                         LÕI TỰ HỌC: học đêm từ kết quả cổng chất lượng → Tu-duy/ trên NAS
├── van-hanh/                        LÕI ĐIỀU KHIỂN
│   ├── khoi-dong.sh, launchd/       bật các đội, mẫu dịch vụ nền macOS
│   ├── tri_nao.py                   sinh "trí não" Obsidian cho dự án
│   └── dieu-khien/                  tự đăng YouTube, bản dịch tiếng Việt, hashtag SEO, báo cáo ngày,
│       ├── lich-claude/             số liệu + giữ chân; lịch Claude: học viral (ngày), tự học (tuần),
│       └── launchd/                 báo cáo tuần, kế hoạch tháng
├── docs/, van-hanh-youtube/, .claude/   tài liệu, kế hoạch, agent và skill dùng chung
└── QUY-TAC-COT-LOI.md               luật gốc
```

Trên NAS, mỗi dự án có một thư mục gốc riêng (`nas_root`) với cùng cây con:

```
<nas_root>/
├── 00_TRI_NAO/   Tu-duy/ (nguyên tắc viết, bài học, viral, điểm kịch bản, phong cách dựng), Bao-cao/ (ngay, tuan, thang, so-lieu)
├── 05_DAU_RA/    thành phẩm theo kênh
├── 06_DU_LIEU/   đề tài, hàng chờ kịch bản, cache cảnh quay + giọng, sổ đã đăng
└── 07_NHAT_KY/   nhật ký các đội
```

## Các bước

1. **Cấu hình dự án**: chép `dia-danh-studio/config/du-an.yaml` thành `du-an.<ten-du-an>.yaml`, sửa `ten`, `nas_mount`,
   `nas_root`, `home`, ngưỡng. Chép `channels.yaml` và viết lại danh sách kênh của dự án.
2. **Trỏ lõi sang dự án**: mỗi đội đọc biến môi trường `CONTENT_YTB_DU_AN=/đường/dẫn/du-an.<ten>.yaml`
   (xem `studio/du_an.py`). Đặt biến này trong `van-hanh/khoi-dong.sh` hoặc plist launchd của dự án.
3. **Tạo cây NAS**: `python -m tools.kiem_quy_tac` báo thư mục bắt buộc còn thiếu (theo `cay-thu-muc.yaml`).
4. **Khóa**: `cp dia-danh-studio/.env.example dia-danh-studio/.env` rồi tự điền. Đăng nhập YouTube nằm trong
   `credentials.json` / `tokens.json` của máy, không bao giờ đưa lên Git.
5. **Điều khiển**: bot Zalo dùng `ZALO_BOT_TOKEN`; cờ dừng là `DUNG.flag` / `DUNG-<đội>.flag` trong `06_DU_LIEU`
   của dự án, nên mỗi dự án dừng/chạy riêng.
6. **Lịch vận hành**: chép các tệp trong `van-hanh/dieu-khien/lich-claude/` thành lịch của dự án, thay đường dẫn
   `<nas_root>` và tên kênh. Báo cáo ngày + tự đăng chạy bằng launchd (`van-hanh/dieu-khien/launchd/`).

## Còn gắn với dự án mẫu (sẽ tách tiếp)

Các script trong `van-hanh/dieu-khien/` (tự đăng, báo cáo) và lịch Claude vẫn ghi thẳng đường dẫn NAS và tên kênh
của dự án địa danh (`/Volumes/NAS_DATA/KENH_YTB_DIA_DANH`, kênh `before-you-visit`). Dự án mới cần sửa các dòng đó
cho tới khi chúng đọc từ `du-an.yaml` như phần lõi máy.
