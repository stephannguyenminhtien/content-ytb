#!/bin/bash
# Trỏ output/ và data/ sang NAS (chạy 1 lần sau khi lấy mã nguồn mới).
cd "$(dirname "$0")"
N=/Volumes/NAS_DATA/KENH_YTB_DIA_DANH
CY_NAS=""; eval "$(.venv/bin/python -m studio.du_an --sh 2>/dev/null)"; [ -n "$CY_NAS" ] && N="$CY_NAS"  # config/du-an.yaml
[ -d "$N" ] || { echo "NAS chưa gắn."; exit 1; }
for pair in "output:05_DAU_RA" "data:06_DU_LIEU"; do
  l=${pair%%:*}; t=${pair##*:}
  if [ -L "$l" ]; then continue; fi
  if [ -d "$l" ]; then cp -Rn "$l"/. "$N/$t"/ && mv "$l" "$l.cu-$(date +%s)"; fi
  ln -s "$N/$t" "$l"
done
ls -l output data
