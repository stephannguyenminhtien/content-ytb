#!/bin/bash
# Giọng thật chạy trên máy (tương đương CAI-GIONG-THAT.bat): VieNeu-TTS (Việt) + Kokoro (Anh).
set -e
cd "$(dirname "$0")"
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"
[ -d .venv ] || { echo "Chạy cai-dat-mac.command trước."; exit 1; }
"$UV" pip install --python .venv/bin/python -r requirements-giong-that.txt
command -v espeak-ng >/dev/null || echo "Kokoro cần espeak-ng: brew install espeak-ng"
echo "Muốn dùng giọng của anh: ghi âm 5-8 giây, lưu thành assets/voices/default.wav"
