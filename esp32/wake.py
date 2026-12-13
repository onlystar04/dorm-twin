# 보드가 바빠서(멈춰서) 컴퓨터 말을 안 들을 때: 보드를 새로 켜고, 켜지자마자 멈춰 세움
# 사용: python wake.py COM13
import sys, time
import serial

port = sys.argv[1]
s = serial.Serial()
s.port, s.baudrate, s.timeout = port, 115200, 0.1
s.dtr = False
s.rts = False
try:
    s.open()
except Exception as e:
    print("  포트를 못 열었어요:", e, "→ 다른 bat 창(3_작동_보기 등)을 닫고 다시 해 주세요")
    sys.exit(1)
s.rts = True          # EN(RST) 버튼 누른 것과 같음
time.sleep(0.15)
s.rts = False
end = time.time() + 4
got = b""
while time.time() < end:
    s.write(b"\x03")  # Ctrl-C: 코드 멈추기
    time.sleep(0.1)
    got += s.read(512)
s.close()
print("  보드 깨우기 완료" + (" (REPL 확인)" if b">>>" in got else ""))
