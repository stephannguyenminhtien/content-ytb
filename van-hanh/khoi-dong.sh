#!/bin/bash
# Bật tất cả các đội nếu chưa chạy (chạy 2 lần cũng an toàn): writer, fetcher, builder, fixer, xem, bot
# + đội chờ khóa Pexels nếu có. Đổi APP nếu mã nguồn nằm chỗ khác.
APP="${APP:-$HOME/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio}"
LOGS="${LOGS:-$HOME/DIA_DANH_STUDIO/logs}"
mkdir -p "$LOGS"
for role in writer fetcher builder fixer xem bot; do
  pgrep -f "tools/dich_vu.sh $role" >/dev/null || nohup /bin/bash "$APP/tools/dich_vu.sh" $role >/dev/null 2>&1 &
done
if [ -x "$HOME/DIA_DANH_STUDIO/cho-khoa-pexels.sh" ]; then
  pgrep -f cho-khoa-pexels.sh >/dev/null || nohup /bin/bash "$HOME/DIA_DANH_STUDIO/cho-khoa-pexels.sh" >> "$LOGS/cho-khoa-pexels.out" 2>&1 &
fi
echo "Đã bật các đội. Xem nhật ký: /Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY"
( sleep 90; cd "$APP" && .venv/bin/python -m studio.bao_zalo "⚠️ Kênh YTB: máy Mac mini vừa khởi động lại, đã tự bật lại các đội." >/dev/null 2>&1 ) &
