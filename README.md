# content-ytb — lõi xây và vận hành kênh YouTube tự động

Một thư mục chứa toàn bộ lõi để **xây kênh** (tìm đề tài, viết kịch bản, dựng video, lồng tiếng) và **vận hành, phát
triển kênh** (tự đăng, báo cáo ngày/tuần/tháng, tự học từ số liệu và video viral, điều khiển qua Zalo, canh gác).
Lõi dùng chung cho nhiều dự án; mỗi dự án chỉ có một tệp cấu hình riêng. Dự án mẫu đi kèm: 10 kênh địa danh du lịch.

**Trước khi dùng phải nạp đủ khoá của chính bạn** (cổng khoá chặn mọi công cụ nếu thiếu): xem mục *Nạp khoá* trong
[HUONG-DAN-THEM-DU-AN.md](HUONG-DAN-THEM-DU-AN.md). Repo không chứa kịch bản, bộ nhớ hay nội dung riêng của kênh nào.

**Đồ thị mã (Graphify):** `graphify-out/GRAPH_REPORT.md` (tóm tắt cụm), `graphify-out/graph.html` (mở bằng trình duyệt), `graphify-out/graph.json` (cho agent). Cập nhật sau khi sửa mã: `pip install graphifyy && graphify update .`; hỏi đồ thị: `graphify explain "beats.build"`, `graphify path "day_chuyen" "dung_v6"`.
**Kỹ năng và công cụ gán theo đội:** `KY-NANG-VA-CONG-CU.md`.
**Repo nối vào lõi:** xem `repo-lien-ket.yaml`; chạy `./lien-ket-repo.sh` để kéo đúng bản ghim. Repo riêng của bạn ghi ở `repo-lien-ket.local.yaml` (không lên Git).

---

Toàn bộ dây chuyền sản xuất 10 kênh YouTube địa danh thế giới.

**Cấu trúc cốt lõi:** máy server (Mac mini) chỉ giữ mã, cấu hình, khóa và dịch vụ nền. Dữ liệu lưu, clip tải về,
nguồn, kịch bản, nhạc nền và thành phẩm đều nằm trên NAS `NAS_DATA/KENH_YTB_DIA_DANH`, đọc ghi trực tiếp từ NAS.
NAS lỗi thì máy lưu tạm trên ổ Mac (tối đa 15 GB) và tự đẩy lên khi NAS về.
**Chuỗi chỉ huy:** chủ kênh → **bot Zalo** (đầu tàu: nhận lệnh, thực thi, báo cáo) → **agency agent**
(`dd-pipeline-orchestrator` phân phối việc) → agent chuyên môn và đội máy Python. Mọi báo cáo về anh đi qua bot Zalo.

**Luật gốc: [QUY-TAC-COT-LOI.md](QUY-TAC-COT-LOI.md)** (thắng mọi tài liệu khác). Kiểm tự động:
`dia-danh-studio/tools/kiem_quy_tac.py` (chỉ đọc).

**Trí não trên Obsidian:** `KENH_YTB_DIA_DANH/00_TRI_NAO/` trong vault NAS_DATA (mở `TRI-NAO.md`, Graph view, `Duong-ong.canvas`).
Sinh lại sau mỗi thay đổi: `python3 van-hanh/tri_nao.py /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/00_TRI_NAO`.
Bộ nhớ của dự án tự ghi ở `van-hanh/tri-nao-bo-nho/` (repo không kèm bộ nhớ của ai).

Đọc tiếp: [docs/DUONG-ONG-VAN-HANH.md](docs/DUONG-ONG-VAN-HANH.md) (các đội, hàng chờ, cổng chất lượng,
lưu tạm khi NAS lỗi, báo lỗi), rồi [BAN-DO-HE-THONG.md](BAN-DO-HE-THONG.md).

| Thư mục | Vai trò |
|---|---|
| `dia-danh-studio/` | máy viết + dựng video (Python). `tools/` = các đội chạy nền, `studio/` = lõi dựng |
| `van-hanh/` | khởi động các đội (`khoi-dong.sh`, `KHOI-DONG-KENH-YTB.command`), mẫu launchd |
| `docs/` | tài liệu đường ống vận hành |
| `.claude/agents/`, `.claude/skills/` | 19 agent `dd-*`, 11 skill `yt-*` |
| `van-hanh-youtube/` | quy trình vận hành, chuẩn chất lượng |

## Cài trên Mac mới

```bash
git clone https://github.com/<owner>/content-ytb.git ~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb
cd ~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio
./cai-dat-mac.command          # tạo .venv (Python 3.12) và cài thư viện
cp .env.example .env           # anh tự điền khóa; không gửi .env cho ai
./noi-nas.sh                   # tạo lối tắt data/ và output/ sang NAS
.venv/bin/python -m tests.test_van_hanh && .venv/bin/python -m tests.test_offline
bash ../van-hanh/khoi-dong.sh  # bật các đội
```

## Không bao giờ đưa lên Git

Khóa (`.env`, `khoa-*.txt`), video, nhạc nền và tệp ghi công nhạc, `data/`, `output/`. Đã chặn trong
`.gitignore` và có kiểm thử giữ luật này.
