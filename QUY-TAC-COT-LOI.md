# Quy tắc cốt lõi — hệ thống tự hành làm video 10 kênh địa danh

Phiên bản 4 · 17/12/2026 · Người chốt: chủ kênh.

Đây là luật gốc của toàn hệ thống. Mọi đội máy, agent, bot Zalo và mọi phiên Claude làm việc trên hệ thống
phải theo tệp này. Khi một tài liệu khác mâu thuẫn với tệp này, **tệp này thắng**.

- Bản cho máy đọc: `dia-danh-studio/config/quy-tac.yaml` (cây thư mục, tên tệp, ngưỡng).
- Bước kiểm tự động: `dia-danh-studio/tools/kiem_quy_tac.py` (chỉ đọc, ghi `07_NHAT_KY/kiem-quy-tac.md`).
- Mã `[Kx]` cạnh một luật = luật đó được bước kiểm tự động soát.

---

## R0. Chuỗi chỉ huy

```mermaid
flowchart TB
  A([Chủ kênh]) -->|lệnh qua Zalo| Z[Bot Zalo — ĐẦU TÀU<br/>nhận lệnh · thực thi · báo cáo]
  Z -->|giao việc| O{{Agency agent<br/>dd-pipeline-orchestrator}}
  O -->|phân phối| AG[Agent chuyên môn dd-*<br/>nghiên cứu · kịch bản · kiểm chứng · QA · SEO · bản quyền]
  O -->|đưa vào hàng chờ| P[Đội máy Python<br/>writer · fetcher · builder · fixer]
  AG -->|kết quả| O
  P -->|BAO-CAO · nhật ký| O
  O -->|tổng hợp| Z
  Z -->|báo cáo| A
```

1. **Bot Zalo là đầu tàu.** Mọi lệnh của anh đi vào qua bot Zalo. Bot thực thi lệnh vận hành ngay (xem R8) và
   là **nơi duy nhất báo cáo cho anh**: kết quả, lỗi, việc cần anh quyết.
2. **Agency agent là tầng phân phối.** `dd-pipeline-orchestrator` nhận việc từ bot, chia cho agent chuyên môn
   (`.claude/agents/dd-*`) hoặc đưa vào hàng chờ của đội máy, rồi gom kết quả gửi lại bot.
3. **Đội máy Python làm khối lượng.** Viết, rà, tải cảnh, dựng, tự sửa chạy liên tục, không tốn token.
4. Không tầng nào bỏ qua tầng trên để báo thẳng cho anh bằng kênh khác. Thông báo đều đi qua bot Zalo.

## R1. Nguyên tắc chung

1. **Dữ liệu ở NAS, máy chỉ giữ nền tảng.** Mac mini chỉ giữ mã, cấu hình, `.env`, dịch vụ nền, nhật ký dịch vụ.
   Đề tài, nguồn, kịch bản, clip tải về, nhạc nền, thành phẩm, báo cáo nằm trên NAS `NAS_DATA/KENH_YTB_DIA_DANH`
   và được đọc ghi trực tiếp từ NAS. `[K: lối tắt data/ output/, đường dẫn ổ Mac trong kịch bản]`
2. **NAS lỗi thì lưu tạm, NAS về thì đẩy lên.** Kho tạm trên Mac tối đa 15 GB. NAS về: đẩy lên, kiểm đủ tệp,
   quay lại NAS. `[K: kho tạm còn dữ liệu khi NAS đã về, vượt 15 GB]`
3. **Không xóa khi anh chưa xác nhận.** Ngoại lệ duy nhất: clip thô của tập **đã dựng xong** và tệp tạm của
   chính máy. Thành phẩm, kịch bản, nhạc, nguồn không bao giờ tự xóa. Dọn dữ liệu cũ: chép sang chỗ mới trước,
   chờ anh xác nhận rồi mới xóa gốc.
4. **Chạy thường không tốn token.** Đội máy dùng Gemini miễn phí, rồi máy cục bộ `qwen3:8b`. Claude/agent chỉ vào
   ở điểm ngoại lệ (R8) hoặc khi anh ra lệnh.
5. **Chỉ sản xuất, không đăng.** Hệ thống không bao giờ đăng YouTube. Anh tự đăng.
6. **Khóa do anh tự nhập.** Claude và agent không gõ khóa, mật khẩu, token. Khóa chỉ nằm trong `.env` trên Mac,
   không lên Git, không lên NAS.
7. **Ổ Mac:** dưới 20 GB cảnh báo, dưới 12 GB các đội tự dừng. `[K]`

## R2. Cây thư mục trên NAS `[K]`

```
KENH_YTB_DIA_DANH/
├── 00_DOC_TRUOC.md, BAN-GIAO.md, SO-DO-DUONG-ONG.md
├── 02_SFX/<loại>/*.mp3 + danh-muc.json + GHI-CONG-SFX.txt   ← kho hiệu ứng + nền âm CC0 (từ 18/12)
├── 02_NHAC_NEN_LUU_TRU/   ← kho nhạc cũ, ngừng dùng, chưa xoá
├── 03_GIONG_MAU/, 04_PHONG_CHU/
├── 05_DAU_RA/
│   ├── KENH/<kênh>/<yyyy-mm-dd>_<slug>/   ← CHỈ thứ dùng để đăng (R6)
│   ├── VIDEO-MAU/, _THU/                  ← video mẫu, dựng thử
│   └── BAO-CAO.md
├── 06_DU_LIEU/
│   ├── de-tai.json
│   ├── kich-ban-ra-soat/  kich-ban-cho/  kich-ban-tam-dung/  kich-ban-da-dung/
│   ├── cache/  (kho cảnh tải về)   nghien-cuu/   storyboard/
│   └── DUNG.flag, DUNG-<đội>.flag (chỉ khi dừng)
└── 07_NHAT_KY/  (nhật ký từng đội, kiem-quy-tac.md, goi-y-sua.md)
```

Thư mục cấp một trong `05_DAU_RA` ngoài danh sách trên bị coi là **sai chỗ**.

## R3. Quy ước đặt tên `[K]`

| Đối tượng | Mẫu | Ví dụ |
|---|---|---|
| Kênh | `before-you-visit`, `worth-it`, `skip-this`, `before-its-gone`, `then-now`, `how-built`, `how-nature`, `hidden-sea`, `tourists-miss` | `worth-it` |
| Tiền tố đề tài | `byv`, `wi`, `st`, `big`, `tn`, `hb`, `hn`, `hsa`, `tm` (theo kênh) | `wi` |
| Mã đề tài | `<tiền tố>-<nơi>` chữ thường, gạch ngang, không dấu | `wi-istanbul` |
| Tệp kịch bản | `<yyyymmddHHMM>_<mã đề tài>.json` | `202612170622_wi-istanbul.json` |
| Dấu đi kèm | `<tên tệp>.danh-sach-canh`, `.tai-xong`, `.dang-dung`, `.LY-DO.txt` | |
| Thư mục tập | `KENH/<kênh>/<yyyy-mm-dd>_<mã đề tài>` | `KENH/worth-it/2026-12-17_wi-istanbul` |

Danh sách kênh gốc nằm ở `tools/day_chuyen.py` (`CHANNELS`) và phải khớp `quy-tac.yaml`.

## R4. Luật nội dung (anh đã chốt)

1. **Video dài 8–15 phút**; cổng đo bằng giọng thật, dự kiến ≥ 8:15. Tiếng Anh cần khoảng ≥ 1.150 từ. `[K]`
2. **Mỗi video có một lý do rõ để xem** (`why_watch`), nói được trong một câu. `[K]`
3. **Số liệu nào cũng có nguồn** (`facts`), không bịa số, không bịa trích dẫn. `[K: có bảng nguồn]`
4. **Hình khớp từng câu.** Mỗi câu ghi cảnh tìm (`query`/`cluster`) nêu tên địa danh và chủ thể cụ thể. `[K]`
5. **Dựng theo cụm toàn – trung – cận:** mỗi câu một cụm ≥ 3 cảnh khác nhau; có flycam thì đưa vào. `[K]`
6. **Hiệu ứng chữ và âm thanh ghi ngay trong kịch bản** (`fx`, `sfx` từng câu). Câu mở đầu luôn có chữ/số bật lên
   ở giây đầu. `[K]`
7. **Video thật, người thật**, không dùng cảnh AI. Ảnh AI chỉ cho thumbnail và không trình bày như ảnh thật.
8. **Lồng tiếng theo thị trường:** bản gốc tiếng Anh (thị trường nước ngoài trước), thêm bản tiếng Việt khớp cùng
   hình. Tên riêng, phụ đề theo đúng ngôn ngữ.
9. **Không dùng nhạc nền, chỉ dùng sfx** (anh chốt 18/12, sau khi YouTube gỡ track tiếng Việt vì bản quyền nhạc): `[K]`
   - Âm thanh chỉ gồm giọng đọc, tiếng chuyển cảnh (whoosh/boom) và nền âm theo từng phần (biển, chợ, chùa, phố…).
   - Nguồn duy nhất: `02_SFX`, tải bằng `tools/tai_kho_sfx.py` từ BigSoundBank.com (CC0, tác giả không đăng ký Content ID);
     mỗi tệp được kiểm trang gốc có dòng CC0 trước khi vào kho. Bản Việt trộn đúng cùng tệp và cùng thời điểm với bản Anh.
   - Bật lại nhạc chỉ khi anh đồng ý: `video.nhac_nen: true` trong `config/settings.yaml`; khi đó áp dụng quy tắc nhạc dưới đây.
   Quy tắc nhạc cũ (anh chốt 17/12, sau khi bài "Lucky Acoustic" bị Content ID gắn ở 16 tập), chỉ dùng khi nhạc được bật lại:
   - **Chỉ dùng:** nhạc CC0 hoặc phạm vi công cộng, nhạc YouTube Audio Library, hoặc nhạc tự tạo.
   - **Chặn:** mọi bài Jamendo, mọi bài CC BY (nghệ sĩ hay thuộc hội bản quyền như BMI, Content ID vẫn gắn dù giấy phép đúng),
     và mọi bài trong `02_NHAC_NEN_LUU_TRU/_cam/` (lý do ghi ở `_cam/LY-DO.txt`).
   - **Ghi công bắt buộc** mỗi bài một dòng trong `GHI-CONG-NHAC.txt`: `<tâm-trạng>/<tệp> | "<tên>" by <tác giả> | <giấy phép> | <link>`.
     Dòng ghi công nhạc (nguồn, giấy phép, link) phải có **cả trong `CREDITS.txt` và trong mô tả video** (`DANG-BAI.txt`, dòng `Music: ...`).
   - **Tập chưa qua kiểm nhạc không vào hàng dựng.** Không có bài nào qua kiểm thì đội dựng giữ hàng và báo bot Zalo.
   - Cổng trong mã: `studio/kiem_nhac.py` (đội dựng chọn nhạc qua `assemble.pick_music`; đội tự sửa kiểm kho nhạc hằng ngày).
10. **Mỗi tập có Shorts** và bản xem trên điện thoại.

## R5. Vòng đời một tập

| # | Bước | Ai làm | Vào | Ra | Cổng phải qua |
|---|---|---|---|---|---|
| 1 | Đề tài | fixer (`de_xuat_de_tai.py`), anh | — | `de-tai.json` | ≥ 20 clip mang đúng tên nơi, ≥ 4 clip có người; luôn giữ ≥ 10 đề tài chờ |
| 2 | Kịch bản | writer; Claude/agent khi máy hết lượt | đề tài | `kich-ban-ra-soat/` | kiểm nguồn; luật R4 |
| 3 | Rà hình | fetcher (`kiem_hinh.ra_soat`) | `kich-ban-ra-soat/` | `kich-ban-cho/` hoặc `kich-ban-tam-dung/` + `.LY-DO.txt` | storyboard: ≥ 85% câu có video thật, ≥ 60% cảnh có người, ≥ 50% câu tìm cảnh có tên nơi, dự kiến ≥ 8:15; Gemini xem ô: ≥ 60% khớp lời, ≥ 50% đúng nơi |
| 4 | Tải cảnh | fetcher (`tai_canh.py`) | `kich-ban-cho/` | `.tai-xong` | — |
| 4b | Kiểm nhạc | builder (`studio/kiem_nhac.py`) | kho nhạc | bài nhạc đạt | chỉ CC0 / phạm vi công cộng / YouTube Audio Library / tự tạo; không Jamendo, không CC BY, không bài trong `_cam/`; có dòng ghi công đủ link. Không có bài đạt thì **không dựng** `[K]` |
| 5 | Dựng | builder (`xoay_vong.py`), khóa `.dang-dung` | `kich-ban-cho/` | `05_DAU_RA/KENH/...` | kiểm xuất: ≥ 8:00, -14 ± 1,5 LUFS, ≤ 1 đoạn đen > 0,5 s, đủ `video.mp4`, `thumbnail.jpg`, `DANG-BAI.txt` (có dòng `Music:`), `CREDITS.txt` `[K]` |
| 6 | Gửi | builder → bot Zalo | thư mục tập | tin Zalo + video điện thoại, 1 dòng `BAO-CAO.md` | kết luận `GỬI ĐƯỢC` / `CẦN XEM` |
| 7 | Dọn | builder (`studio/don_o.py`) | — | — | clip thô và tệp trung gian của tập đã dựng; trong đầu ra chỉ còn thứ để đăng (R6); kịch bản sang `kich-ban-da-dung/` |

Không có bước chấm hình lại sau dựng (anh chốt 17/12): cổng hình là bước 3.

## R6. Đầu ra của một tập: chỉ giữ thứ để đăng `[K]`

Anh chốt 17/12: **thư mục đầu ra chỉ giữ video để đăng YouTube kèm mô tả để đăng.** Thư mục tập chỉ được có:

| Tệp | Vì sao giữ |
|---|---|
| `video.mp4` | video đăng YouTube |
| `DANG-BAI.txt` | tiêu đề, mô tả (có dòng ghi công nhạc `Music: ...`), chương, tag để dán khi đăng |
| `CREDITS.txt` | ghi công nguồn cảnh và nhạc (nguồn, giấy phép, link) |
| `thumbnail.jpg` | ảnh bìa khi đăng |
| `shorts/` | video Shorts để đăng (chỉ tệp .mp4 + mô tả) |

Mọi thứ khác (bản xem điện thoại sau khi anh đã duyệt, âm thanh tách, tệp nháp, storyboard, ảnh thử) **không để trong đầu ra**:
máy dựng ghi chúng vào chỗ tạm và tự dọn khi tập xong. Thứ đã lỡ nằm trong đầu ra thì bước kiểm báo; **xóa vẫn phải
anh xác nhận bằng lời** (R1.3). Danh sách giữ/xóa chi tiết do việc dọn đầu ra chốt với anh.

## R7. Xử lý lỗi và báo cáo

1. **Tự dừng an toàn:** đội lỗi 3 lần liên tiếp tự tạo `DUNG-<đội>.flag`; `DUNG.flag` dừng tất cả.
2. **Tự sửa (fixer, 5 phút/lần):** gỡ tải treo, xóa cache hỏng, diệt tập dựng treo (thử lại tối đa 3 lần),
   mở khóa mồ côi `[K]`, bỏ cờ dừng sau 30 phút (trừ đầy ổ, mất NAS), bật lại đội chết, gắn lại NAS.
3. **Kịch bản bị dừng phải có lý do** trong `.LY-DO.txt`. `[K]`
4. **Báo cáo đi qua bot Zalo:** tập xong (kèm video), báo cáo định kỳ 3 giờ/lần, lỗi cần người. Mỗi vấn đề tối đa
   1 tin/giờ, NAS chập chờn tối đa 1 tin/giờ. Gửi Zalo lỗi không bao giờ làm dừng sản xuất.
5. **Kiểm quy tắc:** `kiem_quy_tac.py` chạy hằng ngày, ghi `07_NHAT_KY/kiem-quy-tac.md`; có lỗi thì bot Zalo báo.
   Bước kiểm **chỉ đọc**: thấy sai thì báo, không tự chuyển hay xóa tệp.

## R8. Quyền hạn

| Việc | Bot Zalo | Agent | Đội máy |
|---|---|---|---|
| Xem tình hình, báo cáo, gửi video | tự làm | tự làm | tự làm |
| Dừng / chạy tiếp dây chuyền, một đội | tự làm theo lệnh anh | — | tự dừng an toàn |
| Thêm đề tài, đổi thứ tự hàng chờ | tự làm theo lệnh anh | đề xuất, đưa vào khi được bot giao | fixer tự giữ ≥ 10 đề tài |
| Viết / sửa kịch bản | giao cho agent | tự làm, **chỉ ghi vào `kich-ban-ra-soat/`**, vẫn qua mọi cổng | writer tự làm |
| Đẩy mã lên nhánh riêng trên Git | theo lệnh anh | mở PR | — |
| Gộp PR, đổi `main`, đổi quy tắc | **cần anh xác nhận** | **cần anh xác nhận** | không |
| Xóa dữ liệu (ngoài clip thô đã dựng) | **cần anh xác nhận** | không | không |
| Nhập khóa, mật khẩu, token | không | không | không |
| Đăng YouTube, chi tiền, mua dịch vụ | không | không | không |
| Nhận kênh ngoài, quyết ưu tiên / xếp hàng | báo anh, ghi quyết định của anh | không | không |
| Duyệt kịch bản kênh ngoài vào hàng dựng | không | soát, đạt thì chuyển, chưa đạt thì trả lại | writer soát |
| Đụng `kich-ban-cho/`, khóa `.dang-dung` | không | không | chỉ builder/fixer |

## R9. Thêm tự động hóa mới

Trước khi thêm đội, lệnh Zalo hay agent chạy theo lịch: `dd-automation-governor` chấm giá trị – rủi ro – chi phí;
thay đổi đi qua PR; không thêm thứ gì làm tăng chi phí cố định khi anh chưa đồng ý.

## R11. Nhận dựng video cho kênh bên ngoài `[K]`

Anh chốt 17/12. Áp dụng cho mọi kênh hoặc dự án ngoài 9 kênh của hệ thống muốn gửi kịch bản nhờ dựng.

1. **Phải báo anh trước.** Kênh nào muốn kết nối, bot Zalo báo anh: tên kênh, ai gửi, số kịch bản, hạn mong muốn.
   Chưa có quyết định của anh thì **không nhận kịch bản nào** của kênh đó.
2. **Anh quyết ưu tiên hay xếp hàng.** Bot Zalo hỏi anh và ghi quyết định vào `06_DU_LIEU/kenh-ngoai/<kênh>/DANG-KY.md`
   (dòng `trang_thai:` là một trong `cho-anh-duyet`, `uu-tien`, `xep-hang`, `tu-choi`). `uu-tien` thì dựng trước các tập
   của hệ thống; `xep-hang` thì vào cuối hàng chờ như mọi tập khác.
3. **Đội kịch bản soát trước khi duyệt.** Kịch bản nhận vào `06_DU_LIEU/kenh-ngoai/<kênh>/nhan/`. Đội kịch bản
   (writer + `dd-fact-gate`, `dd-narratologist`) soát theo đủ luật R4: độ dài, lý do để xem, số liệu có nguồn, cảnh từng câu,
   cụm toàn – trung – cận, hiệu ứng chữ, nhạc hợp lệ.
4. **Chưa đạt thì trả lại.** Kịch bản chuyển sang `kenh-ngoai/<kênh>/tra-lai/` kèm `.LY-DO.txt` ghi rõ phải sửa gì; bot Zalo
   báo bên gửi viết lại. Bản viết lại gửi vào `nhan/` và **soát lại từ đầu**.
5. **Đạt mới dựng.** Chỉ kịch bản đạt mới được chuyển sang `kich-ban-ra-soat/` (rồi qua mọi cổng R5 như tập của hệ thống),
   với `meta.nguon: kenh-ngoai/<kênh>` và `meta.duyet_kich_ban: {nguoi, ngay}`. Không dựng kịch bản ngoài chưa duyệt.
6. Thành phẩm của kênh ngoài để ở `05_DAU_RA/KENH/ngoai-<kênh>/`, theo R6.

## R10. Đổi quy tắc

1. Chỉ chủ kênh chốt đổi quy tắc. Ai muốn đổi (Claude, agent, bot) thì đề xuất qua bot Zalo hoặc PR.
2. Sửa **cùng lúc** tệp này và `config/quy-tac.yaml` trong một PR; tăng số phiên bản ở đầu tệp; ghi ngày và lý do
   vào mục Lịch sử bên dưới.
3. Chạy `.venv/bin/python -m tests.test_van_hanh` trước khi gộp.
4. Gộp xong: chép tệp này lên NAS (`KENH_YTB_DIA_DANH/QUY-TAC-COT-LOI.md`).

## Lịch sử

| Phiên bản | Ngày | Thay đổi |
|---|---|---|
| 4 | 17/12/2026 | R11: nhận dựng cho kênh bên ngoài — báo anh, anh quyết ưu tiên/xếp hàng, đội kịch bản soát, chưa đạt trả lại viết lại, đạt mới dựng. |
| 3 | 17/12/2026 | R4.9 + bước 4b: kiểm bản quyền nhạc trước khi dựng; chỉ CC0/phạm vi công cộng/YouTube Audio Library/tự tạo; chặn Jamendo, CC BY, `_cam/`; ghi công nhạc trong cả CREDITS.txt và mô tả video. Lý do: Content ID gắn "Lucky Acoustic" ở 16 tập. |
| 2 | 17/12/2026 | R6: đầu ra chỉ giữ video + mô tả đăng (+ ghi công, ảnh bìa, Shorts); bước kiểm báo thứ thừa. |
| 1 | 17/12/2026 | Bản đầu: chuỗi chỉ huy bot Zalo → agency agent → đội máy; dữ liệu ở NAS; cây và tên tệp; vòng đời tập; luật nội dung; quyền hạn; kiểm tự động. |
