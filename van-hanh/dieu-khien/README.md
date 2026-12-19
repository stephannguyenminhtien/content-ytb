# dieu-khien — vận hành và phát triển kênh

| Tệp | Việc |
|---|---|
| `tu-dang-kenh.py` | tự đăng theo nhịp (1 video dài / 3 ngày, short xen giữa), hashtag SEO, bản dịch tiếng Việt |
| `dang-video.js`, `ban-dich-vi.js` | tải video lên YouTube Data API; thêm tiêu đề/mô tả/phụ đề tiếng Việt vào bản dịch |
| `hashtag-xu-huong.js` | hashtag đang lên theo từ khoá (YouTube search) |
| `bao-cao-kenh.py` | báo cáo Zalo 8h: số liệu, video 7 ngày, bất thường 24 giờ, viral hôm nay; lưu NAS |
| `so-lieu-youtube.js`, `so-lieu-giu-chan.js` | YouTube Analytics: số ngày, video tốt nhất, đường giữ chân từng video |
| `lich-claude/` | lịch Claude: học viral (6h30 ngày), tự học (21h CN), báo cáo tuần (8h30 T2), kế hoạch tháng (ngày 28) |
| `launchd/` | mẫu dịch vụ nền macOS cho tự đăng và báo cáo ngày |

Các script tìm thư mục `youtube-automation-agent/` (có `node_modules/googleapis` và `config/credentials.json`,
`config/tokens.json`) nằm cạnh chúng. Thư mục đó không đưa lên Git.
