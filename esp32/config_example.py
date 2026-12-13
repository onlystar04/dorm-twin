# ==============================================
#  두 보드 공통 설정 (창문·쓰레기통 모두 이 파일 하나)
#  ※ 비밀번호가 들어 있으니 GitHub에는 올리지 마세요
# ==============================================

WIFI_SSID = "뽀쨔낑쁑"            # 핫스팟 이름 (2.4GHz)
WIFI_PASS = "핫스팟 비밀번호"

MY_ID = "0415"                   # 트윈·제어판과 같은 ID

# EMQX Cloud (트윈·제어판과 같은 서버)
BROKER = "g11791ff.ala.asia-southeast1.emqxsl.com"
PORT = 8883
MQTT_USER = "esp32_mpu6050"
MQTT_PASS = "EMQX 비밀번호"
USE_SSL = True

# 휴대폰 알림 (ntfy 앱에서 이 이름을 구독하면 트윈을 안 열어도 알림이 와요)
NTFY_TOPIC = "dormtwin-0415-hb7k2q"

# 알림 기준 (바꾸고 싶으면 숫자만 고치기)
WINDOW_OPEN_ALERT_MIN = 30       # 창문이 이 분 넘게 열려 있으면 알림
TRASH_FULL = 80                  # 쓰레기가 이 % 이상이면 "버릴 때" 알림
TRASH_STALE_HOURS = 96    # 쓰레기를 처음 넣은 뒤 4일 지나면 냄새 주의 알림

# 핀은 보드 종류를 보고 자동으로 정해져요. 다르게 꽂았을 때만 숫자를 넣으세요.
#   새 NodeMCU-32S : 자석 스위치 27 / MPU6050 SDA 21, SCL 22
#   수업용 ESP32-S3 : 자석 스위치 4  / MPU6050 SDA 8,  SCL 9
REED_PIN = None
SDA_PIN = None
SCL_PIN = None

ROLE = "trash"                   # role.txt 가 없을 때만 쓰는 기본값
