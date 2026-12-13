# 쓰레기통 보드: 흔들 뚜껑에 붙인 MPU6050
#   1) 채움 단계(0 비어 있음 ~ 4 가득) : 뚜껑 판을 밀 때 가장 많이 기운 각도로 계산 (꽉 차면 덜 기움)
#   2) 마지막으로 연 시각 · 오늘 연 횟수
#   3) 방치 알림 : 쓰레기를 처음 넣은 뒤 오래 지나면 (양이 적어도) 냄새 주의 알림
import time
from machine import Pin, SoftI2C
import config
import core
from core import BASE, led, notify
from mpu6050 import MPU6050
from tilt import angle_between, Smoother, LidTracker, LEVELS, thresholds

STALE_H = getattr(config, "TRASH_STALE_HOURS", 96)       # 처음 넣은 뒤 이 시간이 지나면 방치 알림
REPEAT_H = 12                                            # 방치 알림은 12시간마다 다시

calib = core.load_json("calib.json", {})
st = core.load_json("state.json", {})
for k, v in (("level", 0), ("votes", 0), ("last_open", None), ("oldest", None), ("full_alerted", False), ("last_stale", None)):
    st.setdefault(k, v)
hist = core.History("trash")
mpu = None
sm = Smoother(0.3)
_ep, _fp = calib.get("empty_peak", 80.0), calib.get("full_peak", 25.0)
_smp = calib.get("samples") or {}
if len(_smp.get("empty") or []) >= 3 and len(_smp.get("full") or []) >= 3:
    _ep, _fp, _ = thresholds(_smp["empty"], _smp["full"])     # 예전 보정 파일도 튀는 값 빼고 다시 계산
tracker = LidTracker(_ep, _fp)
tracker.level, tracker.votes = st["level"], st["votes"]


def save():
    st["level"], st["votes"] = tracker.level, tracker.votes
    core.save_json("state.json", st)


def emptied(source):
    """쓰레기통을 비웠을 때: 트윈의 '비웠어요' 버튼 또는 자동 감지"""
    tracker.reset()
    st["oldest"] = None
    st["full_alerted"] = False
    st["last_stale"] = None
    save()
    hist.add("e")
    print("비움 처리 (%s)" % source)
    send_state(); send_history()


def on_msg(topic, msg):
    if topic == BASE + "/cmd/emptied":
        emptied("트윈 버튼")


link = core.Link("trash", on_msg, [BASE + "/cmd/emptied"])


def send_state(extra=None):
    d = {"level": tracker.level, "level_name": LEVELS[tracker.level], "trash": tracker.percent,
         "votes": tracker.votes, "last_open": st["last_open"], "oldest": st["oldest"],
         "calibrated": "empty_peak" in calib}
    if extra:
        d.update(extra)
    link.publish(BASE + "/sensor/trash", d, retain=True)


def send_history():
    core.send_history_safe(link, hist)


def lid_opened():
    t = core.now_s()
    st["last_open"] = t
    if st["oldest"] is None:
        st["oldest"] = t          # 비운 뒤 처음 넣은 시각
    save()


def push_done(r):
    # 절반 이상이었는데 빈 통만큼 크게 열리면 → 비운 걸로 봄 (버튼 안 눌러도 됨)
    if r["emptied"]:
        hist.add("e")
        print("★ 빈 통만큼 크게 열림 → 비운 걸로 처리")
        st["oldest"] = core.now_s()
        st["full_alerted"] = False
        st["last_stale"] = None
    save()
    print("한 번 밀기 끝 → 최대 %.1f° %s → %s (가득 표 %d/%d)" % (
        r["peak"], "" if r["counted"] else "(살짝이라 안 셈)", LEVELS[r["level"]], tracker.votes, tracker.full_votes))
    send_state({"lid_peak": r["peak"]})
    if hist.add("o", r["level"], r["peak"]):
        send_history()
    if r["level"] == 4 and not st["full_alerted"]:
        st["full_alerted"] = True
        save()
        notify("쓰레기 버릴 때예요", "뚜껑이 %d번 연속으로 조금밖에 안 열렸어요. 쓰레기통이 가득 찬 것 같아요." % tracker.full_votes,
               "wastebasket", 4)
    elif r["level"] == 0:
        st["full_alerted"] = False


def check_stale():
    t = core.now_s()
    old = st["oldest"]
    if not (t and old):
        return
    hours = (t - old) / 3600
    if hours < STALE_H:
        return
    last = st["last_stale"]
    if last and t - last < REPEAT_H * 3600:
        return
    st["last_stale"] = t
    save()
    notify("쓰레기를 넣은 지 %d시간 지났어요" % int(hours),
           "양이 '%s'이어도 오래 두면 냄새가 날 수 있어요. 비운 뒤 뚜껑 판을 끝까지 한 번 밀면 자동으로 '비어 있음'이 돼요." % LEVELS[tracker.level],
           "nose", 4)


def start_sensor():
    """센서가 안 잡혀도 멈추지 않고, 클라우드에 '센서 확인' 상태를 보내면서 5초마다 다시 시도"""
    global mpu
    while True:
        try:
            mpu = MPU6050(SoftI2C(sda=Pin(core.PINS["sda"]), scl=Pin(core.PINS["scl"]), freq=100000))
            mpu.accel()
            return
        except OSError as e:
            print("센서 연결 대기:", e)
            link.loop()
            link.publish(BASE + "/sensor/trash", {"level": tracker.level, "trash": tracker.percent, "error": "sensor",
                                                  "last_open": st["last_open"], "oldest": st["oldest"]}, retain=True)
            led.blink(3)
            time.sleep(5)


def run():
    print("=== 쓰레기통 보드 시작 (SDA %d, SCL %d) ===" % (core.PINS["sda"], core.PINS["scl"]))
    print("기준: %.1f° 이하로 %d번 연속 → 가득 / 가득일 때 %.1f° 넘게 열리면 → 비움" % (tracker.full_peak, tracker.full_votes, (tracker.empty_peak + tracker.full_peak) / 2))
    core.start_watchdog()
    # 1) 먼저 와이파이·클라우드 (센서가 말썽이어도 트윈에는 '켜져 있음'이 보이게)
    core.wifi()
    core.sync_clock()
    link.ensure()
    print("[1/4] 현재 상태 보내는 중")
    send_state()
    print("[2/4] 기록 보내는 중")
    send_history()
    # 2) 센서
    print("[3/4] 센서(MPU6050) 켜는 중")
    start_sensor()
    print("[4/4] 센서 준비 끝 → 이제 뚜껑을 밀어 보세요")
    if "base" in calib:
        base = calib["base"]
    else:
        print("보정 전이라 지금 뚜껑 상태를 '닫힘'으로 잡아요 → 2_쓰레기통_보정하기.bat 실행")
        s = [0.0, 0.0, 0.0]
        for _ in range(50):
            s = [a + b for a, b in zip(s, sm.add(mpu.accel()))]
            time.sleep_ms(20)
        base = [a / 50 for a in s]
    last_live = last_beat = last_print = last_stale = time.ticks_ms()
    synced_once = link.client is not None

    while True:
        now = time.ticks_ms()
        try:
            angle = angle_between(sm.add(mpu.accel()), base)
        except OSError:
            print("센서 읽기 실패 (MPU6050 선 4개 확인)")
            link.loop()
            start_sensor()
            continue

        was_moving = tracker.moving
        r = tracker.update(angle, now)
        if tracker.moving and not was_moving:
            lid_opened()
        if r:
            push_done(r)
        elif tracker.moving and time.ticks_diff(now, last_live) > 200:
            link.publish(BASE + "/sensor/trash/live", {"lid_angle": round(angle, 1)})   # 미는 동안 실시간 각도
            last_live = now

        link.loop()
        if link.client is not None and not synced_once:
            send_state(); send_history()
        synced_once = link.client is not None

        if time.ticks_diff(now, last_beat) > 60000:
            last_beat = now
            send_state()
        if time.ticks_diff(now, last_stale) > 60000:
            last_stale = now
            check_stale()
        if time.ticks_diff(now, last_print) > 700:
            last_print = now
            print("뚜껑 각도 %5.1f°  (최근 밀기 %s)  쓰레기 단계: %s" % (angle, [p[0] for p in tracker.pushes], LEVELS[tracker.level]))
        time.sleep_ms(50)
