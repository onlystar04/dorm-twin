@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================================
echo  쓰레기통(MPU6050) 보드에 코드 올리기
echo ==========================================================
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
echo  보드 깨우는 중... (3초)
python wake.py %PORT%
echo.
echo [1/4] 보드에 있던 main.py 백업 (없으면 오류가 떠도 괜찮아요)
python -m mpremote connect %PORT% cp :main.py backup_old_main.py
echo [2/4] MQTT 라이브러리 확인 (이미 있으면 건너뜀)
python -m mpremote connect %PORT% exec "import umqtt.simple" >nul 2>&1
if errorlevel 1 python -m mpremote connect %PORT% mip install umqtt.simple
echo [3/4] 코드 올리기
echo trash>role.txt
python -m mpremote connect %PORT% cp config.py core.py tilt.py mpu6050.py window_app.py trash_app.py check_window.py calibrate.py main.py role.txt :
if errorlevel 1 goto fail
python -m mpremote connect %PORT% exec "print('  새 코드 확인:', 'OK' if 'thresholds' in open('tilt.py').read() and '[4/4]' in open('trash_app.py').read() else '예전 코드! 다시 실행하세요')"
echo [4/4] 다시 시작
python -m mpremote connect %PORT% reset
echo.
echo  끝! 통에 붙인 뒤 2_쓰레기통_보정하기.bat 을 실행하세요.
pause
goto :eof
:fail
echo.
echo  ※ 코드 올리기 실패! 보드의 RST(EN) 버튼을 누르고 바로 이 파일을 다시 실행하세요.
pause
