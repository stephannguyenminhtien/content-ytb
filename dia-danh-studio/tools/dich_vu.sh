#!/bin/bash
# Background service for Địa Danh Studio (user level, this system only). Usage: dich_vu.sh writer|fetcher|builder
#  writer  : topic → Gemini research + script → storyboard gate → build queue   (tools/day_chuyen.py --khong-dung)
#  fetcher : build queue → download real footage ahead of the builder (tools/tai_canh.py); patient with 429s
#  builder : build queue → picture + EN voice → VI track → checks → NAS → cleanup (tools/xoay_vong.py)
# Safe stops: data/DUNG.flag present (manual or after 3 errors in a row) · local disk < 5 GB (17/12: data lives on the NAS, the Mac only holds build scratch) · NAS not mounted.
ROLE="$1"
APP="$HOME/DIA_DANH_STUDIO/he-thong-loi-kenh-ytb/dia-danh-studio"
# Project paths (content ytb): config/du-an.yaml via studio/du_an.py; old values if python cannot read it.
CY_HOME="$HOME/DIA_DANH_STUDIO"; CY_NAS="/Volumes/NAS_DATA/KENH_YTB_DIA_DANH"
eval "$(cd "$APP" 2>/dev/null && .venv/bin/python -m studio.du_an --sh 2>/dev/null)"
NAS="$CY_NAS"
LOG="$NAS/07_NHAT_KY/dich-vu-$ROLE.log"
cd "$APP" || exit 1
export PYTHONIOENCODING=utf-8 STUDIO_WM_FAST=1 PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
errors=0
say() { echo "$(date '+%Y-%m-%d %H:%M:%S') [$ROLE] $*" >> "$LOG" 2>/dev/null || echo "$(date) [$ROLE] $*"; }
while true; do
  if [ "$ROLE" != fixer ] && [ "$ROLE" != bot ] && [ ! -d "$APP/data/" ]; then sleep 120; continue; fi  # data/ points to the NAS or, while it is down, to the local stand-in
  if [ "$ROLE" != bot ] && { [ -f "$APP/data/DUNG.flag" ] || [ -f "$APP/data/DUNG-$ROLE.flag" ]; }; then sleep 120; continue; fi  # the bot must keep listening for 'chạy'
  free=$(df -g "$HOME" | awk 'NR==2{print $4}')  # bot + fixer use no disk: they keep running to report
  if [ "${free:-0}" -lt "${MIN_FREE_GB:-5}" ] && [ "$ROLE" != bot ] && [ "$ROLE" != fixer ] && [ "$ROLE" != xem ]; then say "ổ máy còn ${free} GB (< ${MIN_FREE_GB:-5} GB): tạm dừng"; sleep 900; continue; fi
  if [ "$ROLE" = bot ]; then
    .venv/bin/python tools/bot_zalo.py >> "$CY_HOME/logs/bot.out" 2>&1
  elif [ "$ROLE" = xem ]; then
    /usr/bin/python3 -m http.server 8781 --bind 127.0.0.1 --directory "$APP/output/KENH" >> "$CY_HOME/logs/xem.out" 2>&1
  elif [ "$ROLE" = fixer ]; then
    .venv/bin/python tools/tu_sua.py >> "$CY_HOME/logs/fixer.out" 2>&1
  elif [ "$ROLE" = fetcher ]; then
    STUDIO_WM_FAST=0 .venv/bin/python tools/tai_canh.py >> "$CY_HOME/logs/fetcher.out" 2>&1
  elif [ "$ROLE" = writer ] || [ "$ROLE" = writer2 ]; then
    # anh 17/12: đội viết dùng mô hình local (Ollama), không dùng dịch vụ AI bên ngoài
    # anh 17/12 23:42: lưu tạm trên Mac (tam-viet), mai chuyển NAS; cờ dừng/chạy qua Zalo vẫn là data/DUNG-writer.flag trên NAS
    STUDIO_DATA_DIR=${STUDIO_DATA_DIR:-$HOME/DIA_DANH_STUDIO/tam-viet/KENH_YTB_DIA_DANH/06_DU_LIEU} \
    CONTENT_YTB_DU_AN=${CONTENT_YTB_DU_AN:-$APP/config/du-an.doi-viet-local.yaml} \
    AI_LOCAL=${AI_LOCAL:-1} nice -n 15 .venv/bin/python tools/day_chuyen.py --khong-dung >> "$CY_HOME/logs/writer.out" 2>&1
  else
    .venv/bin/python tools/xoay_vong.py --idle 100000 >> "$CY_HOME/logs/builder.out" 2>&1
  fi
  rc=$?
  if [ $rc -eq 143 ]; then
    say "được dừng có chủ đích (rc=143), chạy lại"; errors=0; sleep 10
  elif [ $rc -ne 0 ]; then
    errors=$((errors + 1)); say "thoát lỗi rc=$rc (lần $errors liên tiếp)"
    if [ $errors -ge 3 ]; then
      echo "$(date "+%F %T") $ROLE dừng sau 3 lỗi liên tiếp; xem $LOG" > "$APP/data/DUNG-$ROLE.flag"; say "DỪNG AN TOÀN: tạo DUNG-$ROLE.flag"
      errors=0
    fi
    sleep 120
  else
    errors=0; sleep 30
  fi
done
