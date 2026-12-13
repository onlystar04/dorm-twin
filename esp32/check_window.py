# 창문 자석 스위치 확인 + 기준 저장 (2_창문_확인하기.bat 이 실행)
import time, json
from machine import Pin
import core

pin = core.PINS["reed"]
reed = Pin(pin, Pin.IN, Pin.PULL_UP)


def wait(msg, sec):
    print("\n" + msg)
    for i in range(sec, 0, -1):
        print("  %d..." % i)
        time.sleep(1)


print("=" * 40)
print(" 창문 자석 스위치 확인 (GPIO %d)" % pin)
print("=" * 40)

wait("1) 창문을 꼭 닫아 주세요. (자석과 스위치가 마주 보게)", 4)
closed = reed.value()
wait("2) 이번엔 창문을 열어 주세요. (자석이 스위치에서 떨어지게)", 5)
opened = reed.value()

if closed == opened:
    print("\n※ 닫을 때와 열 때 값이 같아요 (%d)." % closed)
    print("   - 선 2개가 GPIO %d 와 GND 에 꽂혔는지" % pin)
    print("   - 나사 아래에 선이 꽉 물렸는지")
    print("   - 자석이 스위치의 '줄 표시' 쪽에 1cm 안으로 오는지 확인하고 다시 실행하세요.")
else:
    with open("calib.json", "w") as f:
        json.dump({"role": "window", "reed_closed": closed}, f)
    print("\n좋아요! 닫힘=%d, 열림=%d 로 저장했어요." % (closed, opened))
    print("\n3) 이제 창문을 5번 열고 닫아 보세요. (20초 동안 바뀔 때마다 표시)")
    last = reed.value()
    n = 0
    end = time.ticks_add(time.ticks_ms(), 20000)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        v = reed.value()
        if v != last:
            time.sleep_ms(80)          # 붙는 순간 튀는 신호 무시
            v = reed.value()
            if v != last:
                last = v
                if v != closed:
                    n += 1
                print("  창문 %s  (열린 횟수 %d)" % ("닫힘" if v == closed else "열림", n))
        time.sleep_ms(20)
    print("\n열림 %d번 감지. 실제로 연 횟수와 같으면 성공이에요 → 발표 보정 표에 '%d/5'로 적으세요." % (n, n))
