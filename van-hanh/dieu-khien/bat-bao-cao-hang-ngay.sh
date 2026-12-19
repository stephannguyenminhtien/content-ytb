#!/bin/zsh
# Install the 2 launchd agents: app (127.0.0.1:3456, automation paused) + 08:00 Zalo report.
# Undo: launchctl bootout gui/$(id -u)/com.diadanh.ytagent; launchctl bootout gui/$(id -u)/com.diadanh.baocaokenh
#       rm ~/Library/LaunchAgents/com.diadanh.ytagent.plist ~/Library/LaunchAgents/com.diadanh.baocaokenh.plist
set -e
D="$(cd "$(dirname "$0")" && pwd)/launchd"
for L in com.diadanh.ytagent com.diadanh.baocaokenh; do
  cp "$D/$L.plist" ~/Library/LaunchAgents/
  launchctl bootout gui/$(id -u)/$L 2>/dev/null || true
  launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/$L.plist
done
echo "Đã bật app kênh và báo cáo 08:00."
