#!/bin/bash
# Sinh LaunchAgent cho 6 đội từ mẫu vn.contentytb.diadanh.VAI.plist.mau.
#   bash cai-launchd.sh            # chỉ sinh tệp vào ./ra/ để xem (không đụng máy)
#   bash cai-launchd.sh --cai      # chép vào ~/Library/LaunchAgents và nạp (launchctl bootstrap)
#   bash cai-launchd.sh --go       # gỡ khỏi launchd
# Lưu ý macOS: launchd chỉ đọc được NAS (/Volumes/NAS_DATA) khi /bin/bash và python của .venv đã được cấp
# "Network Volumes" hoặc "Full Disk Access" trong Cài đặt hệ thống > Quyền riêng tư. Chưa cấp thì dùng
# van-hanh/KHOI-DONG-KENH-YTB.command trong Mục đăng nhập như hiện nay.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
APP="${APP:-$HOME/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio}"
LOGS="${LOGS:-$HOME/DIA_DANH_STUDIO/logs}"
ROLES="writer fetcher builder fixer xem bot"
OUT="$HERE/ra"; mkdir -p "$OUT"
for r in $ROLES; do
  sed -e "s#__VAI__#$r#g" -e "s#__APP__#$APP#g" -e "s#__LOGS__#$LOGS#g" "$HERE/vn.contentytb.diadanh.VAI.plist.mau" > "$OUT/vn.contentytb.diadanh.$r.plist"
  plutil -lint -s "$OUT/vn.contentytb.diadanh.$r.plist" >/dev/null
done
case "${1:-}" in
  --cai)
    mkdir -p "$LOGS" "$HOME/Library/LaunchAgents"
    for r in $ROLES; do
      pgrep -f "tools/dich_vu.sh $r" >/dev/null && { echo "Đội $r đang chạy ngoài launchd: tắt nó trước rồi cài lại."; continue; }
      cp "$OUT/vn.contentytb.diadanh.$r.plist" "$HOME/Library/LaunchAgents/"
      launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/vn.contentytb.diadanh.$r.plist" && echo "Đã nạp $r"
    done ;;
  --go)
    for r in $ROLES; do
      launchctl bootout "gui/$(id -u)/vn.contentytb.diadanh.$r" 2>/dev/null && echo "Đã gỡ $r" || true
      rm -f "$HOME/Library/LaunchAgents/vn.contentytb.diadanh.$r.plist"
    done ;;
  *) echo "Đã sinh $(ls "$OUT" | wc -l | tr -d ' ') tệp trong $OUT (chưa cài). Thêm --cai để cài." ;;
esac
