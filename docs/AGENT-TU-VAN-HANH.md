# Agent trong vòng tự vận hành sản xuất

Cập nhật 17/12/2026. Chủ kênh yêu cầu dùng thư viện [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents)
(MIT) để hệ thống tự vận hành. Tài liệu này ghi: mỗi khâu dùng agent nào, agent nào mới lấy thêm, và cách cho
agent chạy tự động mà **không tăng chi phí** và **không chặn các đội đang chạy**.

Đọc kèm: [DUONG-ONG-VAN-HANH.md](DUONG-ONG-VAN-HANH.md) (các đội Python và hàng chờ).

## 0. Chuỗi chỉ huy (chủ kênh chốt 17/12)

**Bot Zalo là đầu tàu**: nơi anh đưa lệnh xuống, nơi lệnh được thực thi, và là nơi duy nhất báo cáo cho anh.
**Dưới bot Zalo là agency agent** (`dd-pipeline-orchestrator`): nhận việc từ bot và phân phối cho agent chuyên môn
hoặc đội máy, rồi gom kết quả gửi lại bot. Luật đầy đủ và quyền hạn từng tầng: [QUY-TAC-COT-LOI.md](../QUY-TAC-COT-LOI.md) mục R0 và R8.

```mermaid
flowchart TB
  A([Chủ kênh]) -->|lệnh| Z[Bot Zalo — đầu tàu<br/>nhận lệnh · thực thi · báo cáo]
  Z -->|giao việc| O{{dd-pipeline-orchestrator}}
  O --> AG[agent dd-*]
  O --> P[đội máy Python]
  AG --> O
  P --> O
  O -->|kết quả| Z -->|báo cáo| A
```

## 1. Nguyên tắc: máy làm khối lượng, agent xử lý ngoại lệ

- Các đội Python (`writer`, `fetcher`, `builder`, `fixer`, `bot`) làm 100% khối lượng hằng ngày, không tốn token Claude.
- Agent chỉ được gọi ở **điểm ngoại lệ**, nơi máy đã dừng lại và ghi lý do: Gemini hết lượt, kịch bản trượt cổng,
  tập `CẦN XEM`, lỗi lặp lại trong `tu-sua.log`, và bản tin sáng.
- Agent **chỉ ghi vào chỗ đầu vào của hàng chờ** (`kich-ban-ra-soat/`, `de-tai.json`) hoặc ghi báo cáo. Agent không
  bao giờ sửa `kich-ban-cho/`, không đụng khóa `.dang-dung`, không dừng đội, không đọc/ghi `.env`, không đăng YouTube.
  Mọi thứ agent viết vẫn đi qua đúng các cổng chất lượng như kịch bản máy viết.

## 2. Sơ đồ khâu → agent

```mermaid
flowchart TB
  subgraph Python["Đội Python (không tốn token)"]
    W[writer<br/>day_chuyen.py] --> F[fetcher<br/>kiem_hinh + tai_canh] --> B[builder<br/>xoay_vong.py] --> R[BAO-CAO.md]
    FX[fixer<br/>tu_sua.py]
  end
  subgraph Agent["Agent (chỉ ở điểm ngoại lệ)"]
    O{{dd-pipeline-orchestrator}}
    O -->|Gemini hết lượt| S1[dd-research-synthesist + dd-historian/geographer<br/>→ dd-narratologist → dd-fact-gate]
    O -->|trượt cổng hình| S2[dd-visual-storyteller<br/>viết lại cụm cảnh]
    O -->|tập CẦN XEM| S3[dd-video-qa → dd-video-editor]
    O -->|đóng gói tập xong| S4[dd-youtube-optimizer + dd-seo-specialist<br/>dd-thumbnail-prompt, dd-rights-checker]
    FX -->|CẢNH BÁO lặp lại| S5[dd-ops-maintainer → PR]
    R --> S6[dd-daily-brief → chủ kênh 8:45]
  end
  S1 --> RS[(kich-ban-ra-soat)]
  S2 --> RS
  RS --> F
```

## 3. Bảng khâu → agent

| Khâu | Máy đang làm | Agent khi cần người/AI | Ghi chú |
|---|---|---|---|
| Nghiên cứu đề tài | `de_xuat_de_tai.py` (Gemini, đủ cảnh trước) | `dd-trend-researcher`, `dd-cultural-intelligence` | 1 lần/tuần cùng skill `yt-plan`, không trùng giữa 10 kênh |
| Nghiên cứu dữ kiện | `day_chuyen.wiki_research` | `dd-research-synthesist`, `dd-historian`, `dd-geographer`, `dd-anthropologist` | chỉ khi Gemini hết lượt (phương án B) |
| Kịch bản | `day_chuyen.write_script`, `soan_<id>.py` | `dd-narratologist`, `dd-content-creator` | viết xong thả vào `kich-ban-ra-soat` |
| Kiểm chứng | `day_chuyen.fact_gate` | `dd-fact-gate` | mặc định CẦN SỬA tới khi số liệu nào cũng có nguồn |
| Tìm cảnh / khớp hình | `kiem_hinh.ra_soat`, `tai_canh.py` | `dd-visual-storyteller`, `dd-cartography-designer` | khi kịch bản vào `kich-ban-tam-dung` |
| Dựng | `xoay_vong.py`, `dung_v6.py` | `dd-video-editor` | chỉ để chỉnh nhịp/cụm cho tập CẦN XEM |
| SEO, tiêu đề, mô tả, chapter | `package.py` (DANG-BAI.txt) | `dd-youtube-optimizer`, `dd-seo-specialist` | gói đăng; anh tự đăng |
| Bản quyền nhạc và hình | `CREDITS.txt`, `GHI-CONG-NHAC.txt` | `dd-rights-checker` | không thay luật sư |
| Thumbnail | `thumbnail.jpg` tự sinh | `dd-thumbnail-prompt` | ảnh AI không trình bày như ảnh thật |
| Kiểm tập lỗi | `export_checks` → `CẦN XEM` | `dd-video-qa` **(mới)** | bằng chứng là khung hình + số đo ffmpeg |
| Vận hành, lỗi lặp | `tu_sua.py` | `dd-ops-maintainer` **(mới)** | đề xuất sửa qua PR, không sửa máy đang chạy |
| Thêm tự động hóa mới | — | `dd-automation-governor` **(mới)** | chấm giá trị – rủi ro – chi phí trước khi thêm |
| Điều phối | — | `dd-pipeline-orchestrator` **(mới)**, `dd-studio-producer` | orchestrator xử lý ngoại lệ hằng ngày; producer lo lịch tuần |
| Báo cáo | `BAO-CAO.md`, Zalo | `dd-daily-brief` **(mới)**, `dd-analytics-reporter` | bản tin sáng; số liệu YouTube khi có |

## 4. Agent lấy thêm từ thư viện gốc

Lấy từ bản `dca2ec4` (03/12/2026). Giữ nguyên nội dung gốc, chỉ đổi `name`/`description`, thêm mục
**Áp dụng cho hệ thống 10 kênh địa danh** và dòng ghi nguồn. Giấy phép: `.claude/agents/LICENSE-agency-agents.txt`.

| Agent mới | Tệp gốc |
|---|---|
| `dd-pipeline-orchestrator` | `specialized/agents-orchestrator.md` |
| `dd-ops-maintainer` | `support/support-infrastructure-maintainer.md` |
| `dd-automation-governor` | `specialized/automation-governance-architect.md` |
| `dd-video-qa` | `testing/testing-evidence-collector.md` |
| `dd-daily-brief` | `support/support-executive-summary-generator.md` |

Đã xem nhưng không lấy: `specialized/language-translator.md` (chỉ Tây Ban Nha ↔ Anh), các agent mạng xã hội
Trung Quốc, `marketing-multi-platform-publisher` (hệ thống không đăng bài). Thư viện gốc vẫn không có agent lồng
tiếng TTS và agent tìm footage: hai việc này giữ trong `studio/voice.py` và `studio/footage.py`.

## 5. Cách agent chạy tự động (đề xuất, chưa bật)

Chưa bật trong PR này. Bật từng bước, mỗi bước anh duyệt.

1. **Điểm kích hoạt bằng tệp, không bằng tiến trình mới.** Các đội Python đã ghi sẵn dấu hiệu: tệp trong
   `kich-ban-tam-dung/` + `.LY-DO.txt`, dòng `CẦN XEM` trong `BAO-CAO.md`, dòng `CẢNH BÁO` trong `tu-sua.log`,
   dòng "Gemini chưa dùng được" trong `day-chuyen.log`. Không cần thêm đội hay sửa đội đang chạy.
2. **Một lượt chạy theo lịch mỗi sáng (8:30)**, dùng Claude Code chế độ không tương tác trên Mac mini:
   `claude -p "dùng agent dd-pipeline-orchestrator, xử lý tối đa 1 ngoại lệ, rồi dd-daily-brief"`
   trong thư mục `dia-danh-studio`. Kết quả: bản tin ở `05_DAU_RA/BAN-TIN-<ngày>.md`, gửi Zalo bằng `studio/bao_zalo.py`.
3. **Gọi theo yêu cầu qua Zalo**: anh ra lệnh cho bot (ví dụ `xử lý`), bot giao cho `dd-pipeline-orchestrator`,
   kết quả quay về bot rồi báo anh. Mọi báo cáo của agent đều đi qua bot Zalo, không báo theo kênh khác.
4. **Giới hạn chi phí**: tối đa 1 ngoại lệ/lượt, 1 lượt tự động/ngày; dùng gói Claude đang có, không cần
   `ANTHROPIC_API_KEY`. Kịch bản viết thay vẫn đi qua storyboard + Gemini xem ô như bình thường.
5. **Không chặn đội đang chạy**: lượt agent chạy `nice -n 15`, không giữ khóa nào, có cờ riêng
   `data/DUNG-agent.flag` để tắt. `dd-automation-governor` chấm bước 2 và 3 trước khi bật.
