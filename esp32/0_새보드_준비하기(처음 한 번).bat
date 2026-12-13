@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================================
echo  새 NodeMCU-32S 보드에 MicroPython 깔기 (보드마다 처음 한 번만)
echo  ※ 수업용 ESP32-S3 보드는 이미 깔려 있어서 이 단계 건너뛰기
echo ==========================================================
echo.
echo [1/4] 필요한 프로그램 설치 (조금 걸려요)
python -m pip install --quiet --upgrade esptool mpremote pyserial
if not exist firmware mkdir firmware
set BIN=
for %%f in (firmware\ESP32_GENERIC*.bin) do set BIN=%%f
if not "%BIN%"=="" goto havebin
echo [2/4] MicroPython 파일 내려받기
powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://micropython.org/resources/firmware/ESP32_GENERIC-20241129-v1.24.1.bin' -OutFile 'firmware\ESP32_GENERIC-20241129-v1.24.1.bin'"
for %%f in (firmware\ESP32_GENERIC*.bin) do set BIN=%%f
if not "%BIN%"=="" goto havebin
echo.
echo  내려받기 실패. 인터넷에서 micropython.org/download/ESP32_GENERIC 에 들어가
echo  맨 위 .bin 파일을 받아서 이 폴더의 firmware 폴더에 넣고 다시 실행하세요.
pause
exit /b
:havebin
echo [2/4] MicroPython 파일: %BIN%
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
echo.
echo [3/4] 보드 지우기  ※ "Connecting...." 에서 멈추면 보드의 BOOT 버튼을 누르고 있으세요
python -m esptool --chip esp32 --port %PORT% erase_flash
echo [4/4] MicroPython 깔기
python -m esptool --chip esp32 --port %PORT% --baud 460800 write_flash -z 0x1000 "%BIN%"
echo.
echo  끝! 이제 1_창문보드_올리기.bat 또는 1_쓰레기통보드_올리기.bat 을 실행하세요.
pause
