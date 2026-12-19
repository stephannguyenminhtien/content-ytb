@echo off
cd /d %~dp0
echo Cai bo giong that (VieNeu-TTS + Kokoro)...
python -m pip install -r requirements-giong-that.txt
echo.
echo Kokoro can them espeak-ng: tai ban .msi tai https://github.com/espeak-ng/espeak-ng/releases
echo Muon dung giong cua anh: ghi am 5-8 giay, luu thanh assets\voices\default.wav
pause
