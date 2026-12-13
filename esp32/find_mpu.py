# MPU6050이 어느 핀에 꽂혀 있는지 찾아서 저장 (4_센서_찾기.bat 이 실행)
import os, json, time
from machine import Pin, SoftI2C

m = os.uname().machine
S3 = "S3" in m
print("보드:", m)
if S3:
    pairs = [(8, 9), (9, 8), (4, 5), (5, 4), (1, 2), (2, 1), (10, 11), (11, 10), (17, 18), (18, 17), (15, 16), (16, 15)]
else:
    pairs = [(21, 22), (22, 21), (16, 17), (17, 16), (18, 19), (19, 18), (25, 26), (26, 25),
             (32, 33), (33, 32), (13, 14), (14, 13), (4, 5), (5, 4)]

found = None
for sda, scl in pairs:
    try:
        bus = SoftI2C(sda=Pin(sda), scl=Pin(scl), freq=100000)
        addrs = bus.scan()
    except Exception:
        continue
    if 0x68 in addrs or 0x69 in addrs:
        found = (sda, scl)
        print("\n찾았어요!  SDA = %d번,  SCL = %d번  (주소 %s)" % (sda, scl, [hex(a) for a in addrs]))
        break
    time.sleep_ms(50)

if found:
    # 잘 읽히는지 100번 시험 (선이 헐거우면 여기서 실패가 섞여 나와요)
    from mpu6050 import MPU6050
    bus = SoftI2C(sda=Pin(found[0]), scl=Pin(found[1]), freq=100000)
    ok = bad = 0
    try:
        mpu = MPU6050(bus)
        for _ in range(100):
            try:
                bus.readfrom_mem(mpu.addr, 0x3B, 6)
                ok += 1
            except OSError:
                bad += 1
            time.sleep_ms(20)
    except OSError:
        bad = 100
    print("읽기 시험: 성공 %d번 / 실패 %d번" % (ok, bad))
    if bad > 10:
        print("※ 실패가 많아요 = 선이 헐거운 상태예요. 선 4개를 꽉 다시 꽂거나 다른 선으로 바꾼 뒤 다시 실행하세요.")
    with open("pins.json", "w") as f:
        json.dump({"sda": found[0], "scl": found[1]}, f)
    print("이 핀으로 저장했어요. 선을 다시 꽂을 필요 없어요.")
    print("→ 이제 2_쓰레기통_보정하기.bat 을 다시 실행하세요.")
else:
    print("\n어느 핀에서도 MPU6050이 안 보여요. 아래를 확인하세요:")
    print(" 1) MPU6050 보드의 작은 초록 불이 켜져 있나요?  안 켜지면 VCC·GND 선 문제 (VCC→3V3, GND→GND)")
    print(" 2) 핀이 MPU6050에 '납땜'돼 있나요?  그냥 끼워만 둔 핀은 연결이 안 돼요")
    print(" 3) 점퍼선이 끝까지 꽉 꽂혔나요?  선 4개를 한 번씩 빼서 다시 꽂아 보세요")
    print(" 4) 다른 점퍼선으로 바꿔 보세요 (선 하나가 불량일 수 있어요)")
