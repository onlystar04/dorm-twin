@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===== 보드가 하는 일 실시간으로 보기 (보면서도 보드는 계속 클라우드에 붙어 있어요 · 끝내려면 창 닫기) =====
set PORT=
for /f "delims=" %%p in ('python pc_port.py') do set PORT=%%p
if not "%PORT%"=="" goto gotport
echo.
echo  ESP32 포트를 자동으로 못 찾았어요. 아래 목록에서 USB 관련 COM 번호를 보세요.
python -m serial.tools.list_ports -v
echo  (아무것도 없으면: 데이터 되는 USB-C 케이블인지, 드라이버가 깔렸는지 확인 → 설명서 2쪽)
set /p PORT=COM 번호를 입력하세요 (예: COM5): 
:gotport
echo  사용할 포트: %PORT%
python -m mpremote connect %PORT% reset
timeout /t 2 >nul
python -m mpremote connect %PORT% repl
pause
