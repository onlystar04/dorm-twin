# 쓰레기통 보정 — 2_쓰레기통_보정하기.bat 이 실행
#   통 상태마다 '평소 버리듯이' 여러 번 밀어서, 몇 도까지 열리는지 범위를 잼
import time, json
from machine import SoftI2C, Pin
import core
from mpu6050 import MPU6050
from tilt import angle_between, Smoother, thresholds

mpu = MPU6050(SoftI2C(sda=Pin(core.PINS["sda"]), scl=Pin(core.PINS["scl"]), freq=100000))
sm = Smoother(0.3)
MOVE, REST = 8.0, 4.0


def countdown(msg, sec):
    print("\n" + msg)
    for i in range(sec, 0, -1):
        print("  %d..." % i)
        time.sleep(1)


def average(sec):
    s = [0.0, 0.0, 0.0]
    n = 0
    end = time.ticks_add(time.ticks_ms(), sec * 1000)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        v = sm.add(mpu.accel())
        s = [a + b for a, b in zip(s, v)]
        n += 1
        time.sleep_ms(20)
    return [a / n for a in s]


def collect(base, sec, want=10):
    """sec초 동안 밀기를 하나씩 찾아서 최대 각도 목록을 돌려줌 (want번 모이면 일찍 끝)"""
    peaks = []
    moving, peak, rest_since = False, 0.0, None
    end = time.ticks_add(time.ticks_ms(), sec * 1000)
    while time.ticks_diff(end, time.ticks_ms()) > 0 and len(peaks) < want:
        a = angle_between(sm.add(mpu.accel()), base)
        now = time.ticks_ms()
        if not moving:
            if a >= MOVE:
                moving, peak, rest_since = True, a, None
        else:
            peak = max(peak, a)
            if a <= REST:
                if rest_since is None:
                    rest_since = now
                elif time.ticks_diff(now, rest_since) > 500:
                    moving = False
                    peaks.append(round(peak, 1))
                    print("  %d번째: 최대 %.1f°" % (len(peaks), peak))
            else:
                rest_since = None
        time.sleep_ms(20)
    return peaks


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


print("=" * 46)
print(" 쓰레기통 보정 — 상태마다 '평소 버리듯이' 10번씩 밀어 주세요")
print("  (세게, 살살 섞어서 OK. 판을 민 뒤 손을 떼서 닫히게 해 주세요)")
print("=" * 46)

countdown("1) 뚜껑 판이 닫힌 상태로 두고 손을 떼세요.", 3)
base = average(2)
print("  닫힘 기준 저장")

countdown("2) [빈 통] 평소처럼 10번 밀어 주세요. (최대 40초)", 2)
empty = collect(base, 40)
half = []
countdown("3) [꽉 찬 통] 꽉 채우고, 있는 힘껏 10번 밀어 주세요. (최대 40초)", 2)
full = collect(base, 40)

if len(empty) < 3 or len(full) < 3:
    print("\n※ 빈 통·꽉 찬 통에서 밀기가 3번 넘게 잡혀야 해요. 다시 실행해 주세요.")
    raise SystemExit

empty_peak, full_peak, odd = thresholds(empty, full)   # 튀는 값은 빼고 기준을 잡음
if full_peak >= empty_peak - 8:
    print("\n※ 빈 통과 꽉 찬 통의 각도가 너무 비슷해요 (%.1f° / %.1f°)." % (empty_peak, full_peak))
    print("   센서를 판 끝 쪽(많이 움직이는 쪽)으로 옮기거나, 꽉 찬 통을 더 꽉 채워서 다시 해 보세요.")
calib = {"role": "trash", "base": base, "empty_peak": empty_peak, "full_peak": full_peak,
         "samples": {"empty": empty, "half": half, "full": full}}
with open("calib.json", "w") as f:
    json.dump(calib, f)

print("\n" + "=" * 46)
print(" 보정 끝! (발표 자료 보정 표에 그대로 옮기세요)")
print("  빈 통   :", empty, "→ 가운데 %.1f°" % empty_peak)
if half:
    print("  반쯤    :", half, "→ 가운데 %.1f°" % median(half))
print("  꽉 찬 통:", full, "→ 가득 기준 %.1f°" % full_peak)
if odd:
    print("  (꽉 찬 통인데 너무 크게 열린 %s 는 잘못 민 걸로 보고 뺐어요)" % odd)
print("  → 뚜껑이 %.1f° 이하로만 2번 연속 열리면 '가득', 가득일 때 %.1f° 넘게 열리면 '비움'" % (full_peak, (empty_peak + full_peak) / 2))
print("=" * 46)
print("이제 보드 RST 버튼을 누르거나 USB를 다시 꽂으면 새 기준으로 돌아가요.")
