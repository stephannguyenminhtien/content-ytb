#!/bin/bash
# Bộ cài cho macOS (tương đương CAI-DAT.bat). Chạy 1 lần.
# Cài vào môi trường Python riêng .venv trong thư mục này, không đụng Python hệ thống.
set -e
cd "$(dirname "$0")"
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"
if [ ! -x "$UV" ]; then
  echo "Chưa có uv. Cài bằng: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1
fi
command -v ffmpeg >/dev/null || { echo "Chưa có ffmpeg. Cài bằng: brew install ffmpeg"; exit 1; }
[ -d .venv ] || "$UV" venv --python 3.12 .venv
"$UV" pip install --python .venv/bin/python -r requirements.txt
[ -f .env ] || { cp .env.example .env; chmod 600 .env; echo "Đã tạo .env — mở ra điền khóa API."; }
echo "Xong. Thử: ./chay.sh channels"
