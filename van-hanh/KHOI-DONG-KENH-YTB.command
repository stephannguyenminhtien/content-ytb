#!/bin/bash
# Thêm tệp này vào Cài đặt hệ thống > Mục đăng nhập: sau khi đăng nhập, chờ NAS, gắn NAS, rồi bật các đội.
sleep 60
osascript -e 'mount volume "smb://USER@NAS.local/NAS_DATA"' >/dev/null 2>&1 || osascript -e 'mount volume "smb://USER@NAS_IP/NAS_DATA"' >/dev/null 2>&1
/bin/bash "$(cd "$(dirname "$0")" && pwd)/khoi-dong.sh"
