---
name: yt-script
description: >-
  Write a YouTube video script from a raw idea - hook options off 21
  formulas, scored, then the full spoken script with the retention beats
  marked. Use whenever the user wants a video script, a hook, an opening
  line, "what should I say", "write my next video", or is about to record
  and does not have the first fifteen seconds yet.
---

# yt-script

> **Hệ thống 10 kênh Địa Danh Thế Giới:** trước khi chạy, đọc `van-hanh-youtube/youtube-agent-skill/voice.md` (bản gốc: `van-hanh-youtube/youtube-agent-skill/voice.md`), `dia-danh-studio/config/channels.yaml` (câu hỏi gốc, `must_not`, giọng, `nlp_focus` của từng kênh) và `dia-danh-studio/prompts/nlp_eeat_framework.md`. Các file đó thắng chỉ dẫn trong file này. 10 kênh không bao giờ trùng nội dung: mỗi kênh chỉ trả lời câu hỏi gốc của mình. Mỗi kênh ra 3 bản thị trường (vi/en/ja), viết thẳng bằng ngôn ngữ đó. Skill chỉ viết, chủ kênh tự đăng. Tiết kiệm token: chạy script Python trước, chỉ đọc kết quả.

Biến một địa danh + câu hỏi gốc của kênh thành kịch bản lời dẫn (voice-over) mà người xem nghe hết.

**Tiết kiệm token:** kịch bản thường do studio viết sẵn (`python -m studio make <kênh>` trong `dia-danh-studio`).
Chỉ dùng skill này khi cần viết tay/sửa hook. Chấm hook bằng script, không ước lượng bằng mắt:

```bash
python hookscore.py hooks.txt              # xếp hạng các hook (mỗi dòng một hook)
python hookscore.py --hook "một câu"       # chấm một hook
```

Hook tiếng Việt và tiếng Anh được chấm đủ 5 tiêu chí; tiếng Nhật chưa có bộ từ khóa, chỉ dùng để tham khảo, phải đọc to để duyệt.

## Trước khi viết

1. Xác định kênh và **câu hỏi gốc** trong `channels.yaml`. Kịch bản chỉ trả lời câu hỏi đó, không chạm `must_not`.
   Ví dụ cùng Kim tự tháp Giza: Công Trình Không Tưởng hỏi "xây bằng cách nào"; Bí Ẩn Địa Danh hỏi "điều gì chưa giải thích được"; Đi Đúng Cách hỏi "nên chuẩn bị gì, tốn bao nhiêu". Không kênh nào kể lấn phần kênh khác.
2. E-E-A-T: không bịa trải nghiệm cá nhân ("tôi đã đến"), không bịa con số/nguồn. Mọi số, năm, tên riêng phải có `source_url`; gắn nhãn ĐÃ XÁC NHẬN / GIẢ THUYẾT / TRUYỀN THUYẾT. Thiếu thì ghi vào `open_questions`, không tự điền.
3. Viết thẳng bằng ngôn ngữ thị trường (vi/en/ja), không dịch từng câu; đổi đơn vị và phép so sánh theo `settings.yaml > markets`.

## Khung (video dài 8-15 phút)

1. **Hook 0-15 giây.** Viết NĂM hook theo [21 công thức](hooks.json), chạy `hookscore.py`, giữ hai hook cao nhất, đưa cả hai kèm điểm. Hook phải nói lý do để xem (`why_watch` của kênh). Không chào, không giới thiệu kênh.
   Ví dụ (Thành Phố Biến Mất): "Petra từng nuôi khoảng 20 nghìn người giữa sa mạc. Rồi một trận động đất năm 363 và một con đường thương mại đổi hướng đã khiến nó bị bỏ hoang. Vì sao?" (số liệu trong ví dụ phải có nguồn trong `facts` trước khi dùng)
2. **Bối cảnh 15-60 giây.** Đặt người xem vào chỗ (pacing), nêu câu hỏi gốc.
3. **Thân 3-5 khối.** Mỗi khối: luận điểm → bằng chứng có nguồn → chi tiết giác quan → vòng lặp mở sang khối sau. Dùng ≥ 4 kỹ thuật NLP, bắt buộc có `nlp_focus` của kênh; ghi rõ ở `nlp_techniques`.
4. **Đỉnh.** Chi tiết bất ngờ nhất, đóng vòng lặp lớn đã mở ở hook.
5. **Kết 20-40 giây.** Tóm một câu, ý nghĩa, mời xem một video khác **của chính kênh**. Một lời mời, không ba.

## Cụm cảnh (bắt buộc mỗi đoạn)

Mỗi đoạn kèm `shots` 4-7 cảnh, cụm từ tìm bằng tiếng Anh, theo thứ tự: **Flycam/Toàn → Trung → Cận/Đặc tả**, có cảnh đẹp (flycam, hoàng hôn, timelapse) thì thêm. Đoạn mới mở bằng cụm mới (flycam hoặc toàn).
Ví dụ: `aerial "Petra Jordan aerial"` → `wide "Petra Treasury"` → `medium "Petra Siq canyon walk"` → `close "Petra carved sandstone"` → `detail "Nabataean inscription"`.

## Trả về

- hai hook tốt nhất kèm bảng điểm
- kịch bản theo đoạn, mỗi đoạn có `[CẢNH: ...]` theo cụm và nhãn nguồn
- ước lượng thời lượng: vi/en 150 từ/phút, ja 330 ký tự/phút; phải nằm trong 8-15 phút
- một dòng: hook thắng dùng công thức nào, vì sao hợp câu hỏi gốc của kênh

Định dạng JSON mẫu để dựng không tốn API: `dia-danh-studio/samples/kim-tu-thap-giza.vi.json` → `python -m studio render <script.json> --channel <id> --landmark "<tên tiếng Anh>"`.

## Cổng duyệt

Skill không đăng gì. Skill viết, chủ kênh tự đăng. Mỗi lần chạy kết thúc bằng khối để copy, và dòng cuối luôn là câu hỏi: **dùng luôn, hay sửa?**
