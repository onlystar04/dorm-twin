# 창문 보드: 자석 스위치(리드 스위치)로 열림/닫힘
#   자석이 스위치에 붙어 있으면 = 창문 닫힘, 떨어지면 = 열림
import time, json
from machine import Pin
import config
import core
from core import BASE, led, notify

OPEN_ALERT_MIN = getattr(config, "WINDOW_OPEN_ALERT_MIN", 30)   # 이만큼 열려 있으면 알림
HOLD_MS = 400                                                    # 이만큼 같은 값이어야 바뀐 걸로 봄 (흔들림 무시)

calib = core.load_json("calib.json", {})
CLOSED_VALUE = calib.get("reed_closed", 0)   # 자석이 붙었을 때 핀 값 (보통 0)
reed = Pin(core.PINS["reed"], Pin.IN, Pin.PULL_UP)

state = core.load_json("state.json", {})
is_open = None
opened_at = state.get("opened_at")        # 이번에 열린 시각(초)
open_alerted = False
away = False
hist = core.History("window")


def read_open():
    return reed.value() != CLOSED_VALUE


def on_msg(topic, msg):
    global away
    if topic == BASE + "/cmd/away":           # 트윈의 "장기 외출 모드" (트윈 → 보드)
        away = msg in (b"1", b"true", b'{"away":1}', b'{"away":true}')
        led.set(away)                         # 외출 모드면 보드 LED 켜 둠
        print("장기 외출 모드:", away)
        if away and is_open:
            notify("외출 모드인데 창문이 열려 있어요", "나가기 전에 창문을 닫아 주세요.", "window", 4)


link = core.Link("window", on_msg, [BASE + "/cmd/away"])


def send_state():
    link.publish(BASE + "/sensor/window", {"window": 1 if is_open else 0, "opened_at": opened_at}, retain=True)


def send_history():
    core.send_history_safe(link, hist)


def changed(now_open):
    global is_open, opened_at, open_alerted
    is_open = now_open
    t = core.now_s()
    opened_at = t if now_open else None
    open_alerted = False
    core.save_json("state.json", {"opened_at": opened_at})
    print("창문", "열림" if now_open else "닫힘")
    led.blink(2, 60, back=away)
    send_state()
    if hist.add(1 if now_open else 0):
        send_history()
    if now_open and away:
        notify("외출 중에 창문이 열렸어요", "장기 외출 모드인데 창문이 열렸어요. 확인해 주세요.", "rotating_light", 5)


def run():
    global is_open, open_alerted
    print("=== 창문 보드 시작 (핀 %d, 닫힘 값 %d) ===" % (core.PINS["reed"], CLOSED_VALUE))
    core.wifi()
    core.sync_clock()
    link.ensure()
    is_open = read_open()
    send_state()
    send_history()
    cand, cand_since = is_open, time.ticks_ms()
    last_beat = last_print = time.ticks_ms()
    synced_once = link.client is not None

    while True:
        now = time.ticks_ms()
        raw = read_open()
        if raw != cand:
            cand, cand_since = raw, now
        elif raw != is_open and time.ticks_diff(now, cand_since) >= HOLD_MS:
            changed(raw)

        # 오래 열려 있으면 휴대폰 알림 (한 번)
        t = core.now_s()
        if is_open and opened_at and t and not open_alerted and t - opened_at >= OPEN_ALERT_MIN * 60:
            open_alerted = True
            notify("창문이 %d분째 열려 있어요" % OPEN_ALERT_MIN, "환기가 끝났으면 창문을 닫아 주세요.", "window")

        link.loop()
        # 다시 연결되면 현재 상태·기록을 다시 보내 둠
        if link.client is not None and not synced_once:
            send_state(); send_history()
        synced_once = link.client is not None

        if time.ticks_diff(now, last_beat) > 60000:      # 1분마다 현재 상태 다시 보내기
            last_beat = now
            send_state()
        if time.ticks_diff(now, last_print) > 1000:
            last_print = now
            print("자석 %s → 창문 %s" % ("떨어짐" if raw else "붙음", "열림" if is_open else "닫힘"))
        time.sleep_ms(20)
