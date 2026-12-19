@echo off
cd /d %~dp0
python -m pip install -r requirements.txt
echo.
echo Xong. Doi ten .env.example thanh .env va dien khoa API.
pause
