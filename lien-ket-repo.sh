#!/bin/bash
# Kéo mọi repo trong repo-lien-ket.yaml (+ repo-lien-ket.local.yaml nếu có) về đúng bản ghim. Không sửa repo nào.
set -u
GOC=$(cd "$(dirname "$0")" && pwd)
for SO in "$GOC/repo-lien-ket.yaml" "$GOC/repo-lien-ket.local.yaml"; do
  [ -f "$SO" ] || continue
  python3 - "$SO" <<'PY' | while IFS=$'\t' read -r ten url ghim dat; do
import sys, re
ten = url = ghim = dat = ""
def ra():
    if ten and url: print("\t".join([ten, url, ghim or "main", dat or f"van-hanh/lien-ket/{ten}"]))
for d in open(sys.argv[1], encoding="utf-8"):
    m = re.match(r"\s*-?\s*(ten|url|ghim|dat_vao):\s*(\S+)", d)
    if not m: continue
    k, v = m.groups()
    if k == "ten": ra(); ten, url, ghim, dat = v, "", "", ""
    elif k == "url": url = v
    elif k == "ghim": ghim = v
    else: dat = v
ra()
PY
    D="$GOC/$dat"
    if [ -d "$D/.git" ]; then git -C "$D" fetch -q origin; else git clone -q "$url" "$D" || { echo "✗ $ten: không kéo được (repo riêng tư cần quyền)"; continue; }; fi
    git -C "$D" checkout -q "origin/$ghim" 2>/dev/null || git -C "$D" checkout -q "$ghim"
    echo "✓ $ten @ $(git -C "$D" rev-parse --short HEAD) → $dat"
  done
done
