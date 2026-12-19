# Kỹ năng và công cụ nối vào lõi

Lõi không chép mã của các bộ kỹ năng bên ngoài: mỗi máy tự cài từ nguồn gốc (giữ giấy phép tác giả), lõi chỉ ghi
**đội nào dùng gì, gọi thế nào**. Agent dd-* và skill yt-* (Việt hoá) đã kèm trong `.claude/`.

## Gán theo đội

| Đội / việc | Kỹ năng | Cách gọi |
|---|---|---|
| Viết kịch bản | yt-script, yt-shorts, stop-slop, agent dd-narratologist, dd-content-creator, dd-fact-gate | đội viết (`tools/day_chuyen.py`) đọc nguyên tắc + bài học; Claude gọi skill khi viết tay |
| Kiểm duyệt kịch bản | chấm điểm theo thang 10, chưa đạt thì tự sửa, **tối đa 5 vòng**; agent dd-video-qa, dd-rights-checker | `tools/day_chuyen.py` vòng viết, `tools/doi_kich_ban.py` chấm |
| Dựng | yt-edit, agent dd-video-editor, dd-visual-storyteller; tuỳ chọn CapCut MCP (VectCutAPI) để sửa tay | `tools/dung_v6.py` (ffmpeg); CapCut chỉ khi sửa tay |
| SEO, hashtag, đóng gói | yt-seo, yt-package, yt-chapters, claude-seo (AgriciDaniel), agent dd-seo-specialist, dd-youtube-optimizer, dd-thumbnail-prompt | `van-hanh/dieu-khien/hashtag-xu-huong.js`, `tu-dang-kenh.py` |
| Học viral hằng ngày | yt-viral, yt-retention, stop-slop, Exa (nghiên cứu) | lịch Claude `lich-claude/kenh-ytb-hoc-viral-hang-ngay.md` |
| Báo cáo ngày / tuần, kế hoạch tháng | yt-audit, yt-plan, founder-marketing, founder-plan (Jakeschincariol), agent dd-analytics-reporter, dd-daily-brief | `bao-cao-kenh.py`, lịch Claude tuần / tháng |
| Nghiên cứu đề tài | Exa (chính), InsightSocial (số liệu đối thủ), Firecrawl chỉ khi có khoá; agent dd-trend-researcher, dd-research-synthesist | đội viết + lịch Claude |
| Viết mã cho lõi | trailofbits/skills (rà lỗi), tdd-guard (chưa bật) | Claude khi sửa lõi |

## Nguồn kỹ năng (tự cài vào `~/.claude/skills`, không ghi đè cái đã có, không cài hook)

| Nhóm | Nguồn |
|---|---|
| Marketing | coreyhaines31/marketingskills · AgriciDaniel/claude-seo · zubair-trabzada/ai-sales-team-claude · hardikpandya/stop-slop |
| Landing / web | nextlevelbuilder/ui-ux-pro-max-skill · pbakaus/impeccable · vercel-labs/agent-skills |
| Kiểm duyệt | github/awesome-copilot (landing-page-conversion-audit) · syntax-syndicate/marketing-skills · ekinciio/saas-growth-marketing-skills · MengTo (audit-ai-design-slop) · borghei (design-auditor) |
| Kinh doanh | Jakeschincariol (founder skills) |
| Agent | msitarzewski/agency-agents |
| Viết mã | nizos/tdd-guard · trailofbits/skills |

## Công cụ ngoài

| Công cụ | Vai trò | Cần |
|---|---|---|
| Exa | nghiên cứu chính | kết nối Exa trong Claude |
| InsightSocial | số liệu đối thủ YouTube / TikTok | khoá của chủ kênh |
| Firecrawl | cào trang khi cần | chỉ khi chủ kênh cấp khoá |
| CapCut + MCP VectCutAPI | sửa tay video | máy media, xem `repo-lien-ket.yaml` |
| Graphify | đồ thị mã của lõi để agent đọc nhanh | `pip install graphifyy` |
| Postiz | đăng đa nền tảng | đang triển khai, khoá của chủ kênh |
| MCP nội bộ (nhà máy nội dung, cowork) | nối với hệ thống riêng của chủ kênh | ghi ở `repo-lien-ket.local.yaml`, không lên Git |
