@echo off
cd /d %~dp0
chcp 65001 >nul
python -m studio make all
echo.
echo Xong. Mo thu muc output de dang bai.
pause
