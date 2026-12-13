# (컴퓨터에서 실행) ESP32가 꽂힌 COM 포트를 찾아서 출력
import sys
try:
    from serial.tools import list_ports
except ImportError:
    print("")
    sys.exit()
ESP = {0x10C4: "CP210x", 0x1A86: "CH340", 0x303A: "ESP32-S3", 0x0403: "FTDI"}
ports = [p for p in list_ports.comports() if (p.vid or 0) in ESP]
if len(ports) == 1:
    print(ports[0].device)
else:
    sys.stderr.write("ESP32로 보이는 포트: %s\n" % ([p.device + " " + ESP[p.vid] for p in ports] or "없음"))
    print("")
