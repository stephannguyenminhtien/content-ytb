#!/bin/bash
# Tương đương LAM-VIDEO-HOM-NAY.bat: mỗi kênh 1 video. Nhật ký ghi lên NAS.
cd "$(dirname "$0")"
LOG=/Volumes/NAS_DATA/KENH_YTB_DIA_DANH/07_NHAT_KY/$(date +%F_%H%M).log
[ -d /Volumes/NAS_DATA/KENH_YTB_DIA_DANH ] || { echo "NAS chưa gắn (/Volumes/NAS_DATA)."; exit 1; }
./chay.sh make all 2>&1 | tee "$LOG"
echo "Xong. Video ở NAS: NAS_DATA/KENH_YTB_DIA_DANH/05_DAU_RA"
