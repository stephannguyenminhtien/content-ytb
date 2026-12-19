# Đường ống vận hành 10 kênh địa danh

Cập nhật 17/12/2026. Tài liệu ngắn để một người (hoặc một phiên Claude) mới vào biết máy đang chạy thế nào,
hàng chờ nằm đâu, khi nào máy tự dừng, và lỗi được báo ra sao. Chi tiết từng bước nằm ở đầu mỗi tệp trong
`dia-danh-studio/tools/`. Luật gốc: [../QUY-TAC-COT-LOI.md](../QUY-TAC-COT-LOI.md). Agent nào xử lý ngoại lệ ở khâu nào: [AGENT-TU-VAN-HANH.md](AGENT-TU-VAN-HANH.md).

## 1. Cấu trúc cốt lõi (chủ kênh chốt 17/12)

**Máy server (Mac mini) chỉ giữ nền tảng vận hành. Mọi dữ liệu nằm trên NAS và được đọc ghi trực tiếp từ NAS.**

| Nằm ở | Gồm | Đường dẫn |
|---|---|---|
| **Mac mini** | mã nguồn, cấu hình, `.env` (khóa), dịch vụ nền, môi trường Python `.venv`, nhật ký dịch vụ | `~/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb`, `~/DIA_DANH_STUDIO/logs` |
| **NAS** | đề tài, nguồn nghiên cứu, kịch bản và mọi hàng chờ, clip tải về (kho cảnh, cache), nhạc nền + ghi công nhạc, thành phẩm, báo cáo, nhật ký đường ống | `/Volumes/NAS_DATA/KENH_YTB_DIA_DANH` |

Thư mục trên NAS:

| Thư mục NAS | Chứa gì | Mã nguồn thấy ở |
|---|---|---|
| `02_NHAC_NEN` | nhạc nền theo tâm trạng, `GHI-CONG-NHAC.txt` | `settings.yaml` → `paths.music` |
| `05_DAU_RA` | video xong, bản điện thoại, `BAO-CAO.md` | `dia-danh-studio/output/` (lối tắt) |
| `06_DU_LIEU` | `de-tai.json`, các hàng chờ kịch bản, cờ dừng, kho cảnh `cache/` | `dia-danh-studio/data/` (lối tắt) |
| `07_NHAT_KY` | nhật ký từng đội, `goi-y-sua.md` | đường dẫn cứng trong `tools/` |

Hai lối tắt `data/`, `output/` **không nằm trong Git**. Sau khi lấy mã mới, chạy `dia-danh-studio/noi-nas.sh`.

Ngoại lệ duy nhất: khi NAS lỗi, máy lưu tạm trên ổ Mac (tối đa 15 GB, mục 6) rồi đẩy hết lên NAS khi NAS về.
Ổ Mac không giữ clip thô lâu dài: sau mỗi tập, `studio/don_o.py` chỉ dọn clip của tập đã dựng; ổ dưới 15 GB thì dọn mạnh hơn.
Thành phẩm không bao giờ bị xóa.

```mermaid
flowchart LR
  T[de-tai.json<br/>đề tài chờ viết] -->|writer<br/>day_chuyen.py| RS[kich-ban-ra-soat]
  C[Claude viết thay<br/>soan_*.py --tha] --> RS
  RS -->|fetcher: kiem_hinh.ra_soat<br/>storyboard + Gemini xem ô| Q[kich-ban-cho]
  RS -->|trượt cổng| P[kich-ban-tam-dung<br/>+ .LY-DO.txt]
  Q -->|fetcher: tai_canh.py<br/>tải cảnh trước| Q2[kich-ban-cho<br/>+ .tai-xong]
  Q2 -->|builder: xoay_vong.py<br/>khóa .dang-dung| B[dung_v6: hình + giọng EN<br/>am_thanh_phu: giọng VI]
  B --> X[kiểm xuất: ≥ 8 phút,<br/>-14 LUFS, đoạn đen]
  X --> O[05_DAU_RA/KENH/...<br/>+ BAO-CAO.md]
  O --> Z[Zalo: báo + gửi bản điện thoại]
  B --> D[kich-ban-da-dung]
  F[fixer: tu_sua.py<br/>5 phút/lần] -.giám sát.-> RS & Q & B
```

## 2. Các đội

Mỗi đội là một vòng lặp `bash tools/dich_vu.sh <vai>`. Bật tất cả: `van-hanh/khoi-dong.sh` (chạy hai lần
cũng an toàn).

| Vai | Chương trình | Việc | Nhật ký |
|---|---|---|---|
| `writer` | `tools/day_chuyen.py --khong-dung` | đề tài → nghiên cứu Wikipedia → kịch bản EN + VI (Gemini miễn phí; hết lượt thì máy cục bộ `qwen3:8b`, rồi mới tới Claude viết thay bằng `tools/soan_<id>.py --tha`) → kiểm nguồn → `kich-ban-ra-soat` | `07_NHAT_KY/day-chuyen.log` |
| `fetcher` | `tools/tai_canh.py` | rà soát kịch bản chờ, tải cảnh thật trước cho builder, ghi `<tệp>.tai-xong` | `07_NHAT_KY/tai-canh.log` |
| `builder` | `tools/xoay_vong.py` | dựng từng tập (chỉ dùng cảnh đã tải), giọng VI, Shorts, bản điện thoại, kiểm xuất, ghi `BAO-CAO.md`, báo Zalo | `07_NHAT_KY/xoay-vong.log` |
| `fixer` | `tools/tu_sua.py` | tự sửa lỗi 5 phút/lần (mục 5) | `07_NHAT_KY/tu-sua.log` |
| `bot` | `tools/bot_zalo.py` + `tools/lenh_zalo.py` | anh điều khiển bằng Zalo theo bảng lệnh cố định: vận hành (`tình hình`, `dừng`, `chạy`), đề tài, các đội, NAS, Git, nhạc nền; gõ `giúp` để xem đủ | `~/DIA_DANH_STUDIO/logs/bot.out` |
| `xem` | `python -m http.server 8781` | xem video xong qua Tailscale | `~/DIA_DANH_STUDIO/logs/xem.out` |

Luật anh đã chốt: 1 builder + 1 writer trên Mac mini. Chỉ sản xuất, **không đăng YouTube**.

## 3. Hàng chờ (thư mục trong `06_DU_LIEU`)

| Thư mục / tệp | Ai ghi | Ai đọc | Ý nghĩa |
|---|---|---|---|
| `de-tai.json` | anh, fixer (`de_xuat_de_tai.py`) | writer | đề tài; `trang_thai`: `cho` → `dang-viet-<pid>` → xong |
| `kich-ban-ra-soat/*.json` | writer, Claude | fetcher | kịch bản đã viết, chờ rà hình |
| `kich-ban-cho/*.json` | fetcher | builder | đã qua cổng, chờ dựng |
| `kich-ban-cho/<tệp>.tai-xong` | fetcher | builder | cảnh đã tải xong; builder ưu tiên tệp có dấu này |
| `kich-ban-cho/<tệp>.dang-dung` | builder | fixer | khóa tập đang dựng (chứa pid) |
| `kich-ban-tam-dung/` | fetcher | người | trượt cổng, kèm `.LY-DO.txt` |
| `kich-ban-da-dung/` | builder | — | đã dựng |

Writer giữ tối đa một số kịch bản trong `kich-ban-ra-soat` (`GIU_TOI_DA`) để không viết vượt xa tốc độ dựng.

## 4. Cổng chất lượng

| Cổng | Ở đâu | Đạt khi |
|---|---|---|
| Đủ cảnh trước khi viết | `kiem_hinh.du_canh` | ≥ 20 clip mang đúng tên địa danh, ≥ 4 clip có người |
| Kiểm nguồn | `day_chuyen.fact_gate` | số liệu nào cũng có nguồn |
| Độ dài dự kiến | `storyboard.py` | đọc bằng giọng thật ≥ 8:15 (EN ≈ 2,25–2,47 từ/giây → ≥ 1.150–1.300 từ) |
| Storyboard + Gemini xem ô | `kiem_hinh.ra_soat` | ≥ 60% ô khớp lời, ≥ 50% ô đúng nơi (trừ `meta.generic_ok`); trượt thì tự sửa cụm, vẫn trượt thì vào `kich-ban-tam-dung` |
| Kiểm xuất | `day_chuyen.export_checks` | ≥ 8 phút, độ lớn -14 LUFS ± 1,5, tối đa 1 đoạn đen > 0,5 s, đủ `thumbnail.jpg`, `DANG-BAI.txt`, `CREDITS.txt` |
| Kết luận | `xoay_vong.after_build` | `GỬI ĐƯỢC` hoặc `CẦN XEM`, ghi một dòng vào `05_DAU_RA/BAO-CAO.md` |

Anh chốt 17/12: không chấm hình lại sau khi dựng, cổng hình là storyboard trước khi dựng.

## 5. Tự dừng an toàn và tự sửa

`dich_vu.sh` tự nghỉ khi:

- có `data/DUNG.flag` (dừng tất cả, anh nhắn `dừng` qua Zalo) hoặc `data/DUNG-<vai>.flag`;
- ổ Mac còn dưới 12 GB;
- một đội thoát lỗi 3 lần liên tiếp → tự tạo `DUNG-<vai>.flag`.

`tu_sua.py` mỗi 5 phút:

1. diệt tải mạng treo (không dùng CPU 10 phút);
2. xóa video cache hỏng để tải lại;
3. diệt tập dựng treo (45 phút không có dòng nhật ký mới), builder thử lại tối đa 3 lần;
4. mở khóa `.dang-dung` khi builder giữ nó đã chết; bỏ `DUNG-<vai>.flag` sau 30 phút (trừ đầy ổ, mất NAS);
5. bật lại đội có vòng lặp đã chết;
6. trả lại đề tài bị writer chết giữ; luôn giữ ≥ 10 đề tài chờ viết, thiếu thì đề xuất mới (tối đa 1 lần/giờ);
   theo dõi tỷ lệ kịch bản qua cổng 24 giờ, dưới 30% thì báo Zalo; ghi gợi ý sửa lỗi (chỉ đọc) vào `07_NHAT_KY/goi-y-sua.md`;
7. gắn lại NAS (theo tên, rồi theo IP LAN) và chuyển chế độ lưu tạm (mục 6).

## 6. Chế độ lưu tạm khi NAS lỗi

- `studio/goc.py`: NAS trả lời → dùng NAS; không → dùng `~/DIA_DANH_STUDIO/tam-nas/KENH_YTB_DIA_DANH`.
  Kiểm NAS bằng tiến trình con có hạn giờ, vì ổ SMB treo làm Python treo theo.
- Khi NAS mất: fixer trỏ `data/` và `output/` về ổ Mac, khởi động lại các đội, báo Zalo một lần.
  Nhạc nền lấy từ kho tạm có giấy phép `assets/music` (không có trong Git).
- Khi NAS về: `rsync -a --update` lên NAS (không ghi đè bản mới hơn), đếm tệp thiếu; đủ thì trỏ lại NAS,
  đổi tên bản tạm thành `KENH_YTB_DIA_DANH-da-day-len-<giờ>` (anh tự xóa), báo Zalo. Thiếu thì thử lại, báo
  tối đa 30 phút/lần.

## 7. Báo lỗi

| Kênh | Khi nào | Giới hạn |
|---|---|---|
| `07_NHAT_KY/tu-sua.log`, dòng `CẢNH BÁO:` | hàng dựng trống > 30 phút, Gemini hết lượt, tập lỗi/thử lại, ổ < 20 GB, đội chết | 1 dòng/vấn đề/giờ |
| Zalo (`studio/bao_zalo.py`) | NAS mất/về, đồng bộ lỗi, Mac khởi động lại, tập xong (kèm video) | NAS chập chờn: tối đa 1 tin/giờ |
| `05_DAU_RA/BAO-CAO.md` | mỗi tập xong | 1 dòng/tập |
| Zalo báo cáo định kỳ | 3 giờ/lần: tập đã dựng, hàng chờ, lỗi, ổ đĩa | 1 tin/3 giờ |
| Zalo `tình hình` | anh hỏi | bot trả lời trong 90 giây kể cả NAS treo |

Gửi Zalo lỗi không bao giờ làm dừng sản xuất. Thiếu `ZALO_BOT_TOKEN` thì bỏ qua im lặng.

## 8. Khởi động và dịch vụ nền

- Hiện tại: thêm `van-hanh/KHOI-DONG-KENH-YTB.command` vào **Mục đăng nhập** của macOS. Nó chờ 60 giây,
  gắn NAS, rồi chạy `van-hanh/khoi-dong.sh`.
- launchd: `bash van-hanh/launchd/cai-launchd.sh` sinh 6 LaunchAgent từ mẫu (chỉ xem, không cài);
  `--cai` để cài, `--go` để gỡ. Chỉ dùng khi đã cấp quyền **Network Volumes** hoặc **Full Disk Access**
  cho `/bin/bash` và python của `.venv`; nếu chưa, launchd bị macOS chặn đọc NAS ("Operation not permitted").

## 9. Khóa và những gì không bao giờ lên Git

Khóa chỉ nằm trong `dia-danh-studio/.env` trên Mac (mẫu: `.env.example`). Anh tự nhập khóa qua trang một lần;
Claude không gõ khóa. `.gitignore` chặn: `.env`, `data`, `output`, video, `*.mp3`/`*.m4a`,
`GHI-CONG-NHAC*.txt`, `khoa-*.txt`, `.venv/`. Kiểm thử `tests/test_van_hanh.py` kiểm các luật chặn này.

## 10. Kiểm quy tắc hằng ngày

```bash
.venv/bin/python tools/kiem_quy_tac.py          # chỉ đọc; ghi 07_NHAT_KY/kiem-quy-tac.md
.venv/bin/python tools/kiem_quy_tac.py --zalo   # có lỗi thì báo qua bot Zalo
```

Chưa gắn vào đội tự sửa trong PR này (để không đụng đội đang chạy). Bật bằng cách cho `tu_sua.py` gọi lệnh trên
1 lần/ngày, hoặc thêm vào bảng lệnh Zalo (`kiểm quy tắc`).

## 11. Kiểm thử offline

```bash
cd dia-danh-studio
.venv/bin/python -m tests.test_van_hanh   # vài giây: lưu tạm NAS, cú pháp script, mẫu launchd, luật .gitignore
.venv/bin/python -m tests.test_offline    # ~1 phút: dựng thử bằng clip giả, không cần khóa, không cần mạng
.venv/bin/python -m tests.test_du_an      # vài giây: thông số dự án (config/du-an.yaml) cho lõi dùng chung content ytb
```
