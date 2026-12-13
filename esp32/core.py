# 두 보드(창문·쓰레기통)가 같이 쓰는 부분
#   와이파이 · 시계 · MQTT(EMQX Cloud) · 휴대폰 알림(ntfy) · 기록 저장 · 보드 LED
import time, json, os, gc, socket, network
from machine import Pin
import config

BASE = "khu/pcomp/%s" % config.MY_ID          # 수업 규칙의 토픽 앞부분
NAMES = {"window": "창문 센서", "trash": "쓰레기통 센서"}
PEER_ALERT_MS = int(getattr(config, "PEER_ALERT_S", 60) * 1000)   # 다른 보드가 이만큼 끊기면 알림


def role():
    """이 보드가 창문용인지 쓰레기통용인지 (올리기 .bat 가 role.txt 로 정해 줌)"""
    try:
        with open("role.txt") as f:
            r = f.read().strip()
            if r in NAMES:
                return r
    except OSError:
        pass
    return getattr(config, "ROLE", "trash")


# ---------- 보드 종류에 맞는 핀 (자동) ----------
MACHINE = os.uname().machine
IS_S3 = "S3" in MACHINE
if IS_S3:      # 수업 때 쓴 ESP32-S3 보드
    PINS = {"sda": 8, "scl": 9, "reed": 4, "led": None, "np": 48}
else:          # 새로 산 NodeMCU-32S (ESP32)
    PINS = {"sda": 21, "scl": 22, "reed": 27, "led": 2, "np": None}
try:                       # 4_센서_찾기.bat 가 찾아서 저장한 핀이 있으면 그걸 씀
    with open("pins.json") as _f:
        PINS.update(json.load(_f))
except (OSError, ValueError):
    pass
for k, name in (("sda", "SDA_PIN"), ("scl", "SCL_PIN"), ("reed", "REED_PIN")):
    v = getattr(config, name, None)
    if v is not None:
        PINS[k] = v


class Led:
    """보드 LED. 없거나 안 되면 조용히 넘어감"""
    def __init__(self):
        self.p = self.np = None
        try:
            if PINS["led"] is not None:
                self.p = Pin(PINS["led"], Pin.OUT)
            elif PINS["np"] is not None:
                import neopixel
                self.np = neopixel.NeoPixel(Pin(PINS["np"]), 1)
        except Exception:
            pass

    def set(self, on, color=(0, 0, 40)):
        try:
            if self.p:
                self.p.value(1 if on else 0)
            elif self.np:
                self.np[0] = color if on else (0, 0, 0)
                self.np.write()
        except Exception:
            pass

    def blink(self, n=1, ms=80, back=False):
        for _ in range(n):
            self.set(True); time.sleep_ms(ms); self.set(False); time.sleep_ms(ms)
        self.set(back)


led = Led()

# ---------- 와이파이 ----------
wlan = network.WLAN(network.STA_IF)


_wifi_fail = 0


def _see_hotspot():
    """주변 와이파이 목록에 내 핫스팟이 보이는지 (안 보이면 5GHz로 바뀌었거나 꺼진 것)"""
    try:
        want = config.WIFI_SSID.encode()
        for ap in wlan.scan():
            if ap[0] == want:
                return ap[3]            # 신호 세기(dBm)
    except Exception:
        pass
    return None


def wifi(wait_s=20):
    global _wifi_fail
    if wlan.isconnected():
        _wifi_fail = 0
        return True
    # 핫스팟이 껐다 켜졌을 때 ESP32가 '연결 중' 상태에 갇히는 걸 풀어 줌
    try:
        wlan.disconnect()
    except Exception:
        pass
    if _wifi_fail and _wifi_fail % 3 == 0:          # 3번 연속 실패하면 와이파이 칩을 껐다 켬
        wlan.active(False)
        time.sleep_ms(300)
    wlan.active(True)
    try:
        wlan.config(pm=wlan.PM_NONE)      # 와이파이 절전 끄기 → 연결이 덜 끊기고, 보조배터리가 "안 쓰는 줄" 알고 꺼지는 것도 막음
    except Exception:
        pass
    rssi = _see_hotspot()
    if rssi is None:
        print("핫스팟 '%s'이(가) 주변 목록에 안 보여요 → 휴대폰 핫스팟이 2.4GHz인지('호환성 최대화'), 핫스팟 화면을 켜 두었는지 확인 (그래도 연결은 시도해요)" % config.WIFI_SSID)
        print("와이파이 연결 중:", config.WIFI_SSID)
    else:
        print("와이파이 연결 중: %s (신호 %d dBm%s)" % (config.WIFI_SSID, rssi, " · 약해요, 휴대폰을 가까이" if rssi < -75 else ""))
    try:
        wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
    except OSError as e:
        print("와이파이 연결 명령 오류:", e)
    for _ in range(wait_s * 2):
        if wlan.isconnected():
            _wifi_fail = 0
            print("와이파이 연결됨:", wlan.ifconfig()[0])
            return True
        time.sleep_ms(500)
    _wifi_fail += 1
    print("와이파이 연결 실패 (%d번째) → 핫스팟 비밀번호, 연결 기기 수 제한, '허용된 기기만' 설정 확인" % _wifi_fail)
    return False


# ---------- 보안 연결로 큰 메시지를 보낼 때 멈추는 것 막기 ----------
class _ChunkSock:
    """보드(ESP32)의 보안 연결은 1KB 넘는 걸 한 번에 쓰면 멈출 때가 있어서, 512바이트씩 나눠 씀"""
    def __init__(self, sock):
        self._s = sock

    def write(self, buf, n=None):
        mv = memoryview(buf)
        if n is not None:
            mv = mv[:n]
        i = 0
        while i < len(mv):
            w = self._s.write(mv[i:i + 512])
            i += w if w else len(mv[i:i + 512])
        return len(mv)

    def __getattr__(self, k):
        return getattr(self._s, k)


# ---------- 지킴이(watchdog): 보드가 2분 넘게 멈추면 스스로 다시 켜짐 ----------
_wdt = None


def start_watchdog():
    global _wdt
    try:
        from machine import WDT
        _wdt = WDT(timeout=120000)
        print("지킴이 켜짐: 2분 넘게 멈추면 보드가 스스로 다시 켜져요")
    except Exception:
        _wdt = None


def feed():
    if _wdt:
        _wdt.feed()


def send_history_safe(link, hist):
    """기록 보내다 멈춘 적이 있으면(지킴이가 다시 켬) 이번엔 기록은 건너뛰고 센서는 계속 작동"""
    flag = "hist_try_" + hist.fn
    try:
        os.stat(flag)
        print("지난번에 기록 보내다 멈췄어서, 이번엔 기록은 건너뛰어요 (센서·상태는 정상)")
        try:
            os.remove(flag)
        except OSError:
            pass
        return False
    except OSError:
        pass
    try:
        open(flag, "w").close()
    except OSError:
        pass
    gc.collect()
    ok = link.publish(hist.topic, hist.payload(), retain=True)
    try:
        os.remove(flag)
    except OSError:
        pass
    return ok


# ---------- 시계 (기록·알림에 실제 시각이 필요) ----------
EPOCH_OFFSET = 946684800 if time.gmtime(0)[0] == 2000 else 0
_clock_base = None          # (실제 시각 ms) - (켜진 뒤 지난 ms)
_last_ntp = None


def sync_clock():
    global _clock_base, _last_ntp
    _last_ntp = time.ticks_ms()
    try:
        import ntptime
        ntptime.settime()
        _clock_base = (time.time() + EPOCH_OFFSET) * 1000 - time.ticks_ms()
        print("시계 맞춤 완료")
    except Exception as e:
        print("시계 맞추기 실패(나중에 다시):", e)


def maybe_resync():
    # 시계를 못 맞췄으면 2분마다, 맞췄으면 6시간마다 다시
    gap = 120000 if _clock_base is None else 6 * 3600000
    if (_last_ntp is None or time.ticks_diff(time.ticks_ms(), _last_ntp) > gap) and wlan.isconnected():
        sync_clock()


def now_ms():
    return None if _clock_base is None else int(_clock_base + time.ticks_ms())


def now_s():
    t = now_ms()
    return None if t is None else t // 1000


# ---------- 휴대폰 알림 (ntfy) ----------
def notify(title, message, tags="bell", priority=3):
    """ntfy 앱/웹에서 받는 푸시 알림. 트윈 페이지를 안 열어 놔도 와요."""
    topic = getattr(config, "NTFY_TOPIC", "")
    if not topic or not wlan.isconnected():
        return False
    body = json.dumps({"topic": topic, "title": title, "message": message,
                       "tags": [tags], "priority": priority}).encode()
    head = ("POST / HTTP/1.0\r\nHost: ntfy.sh\r\nContent-Type: application/json\r\n"
            "Content-Length: %d\r\n\r\n" % len(body)).encode()
    gc.collect()
    for port in (80, 443):            # 먼저 가벼운 http, 안 되면 https
        s = None
        try:
            addr = socket.getaddrinfo("ntfy.sh", port)[0][-1]
            s = socket.socket()
            s.settimeout(6)
            s.connect(addr)
            if port == 443:
                import ssl
                s = ssl.wrap_socket(s, server_hostname="ntfy.sh")
            s.write(head + body)
            res = s.read(12) or b""
            s.close()
            if b" 200" in res:
                print("휴대폰 알림 보냄:", title)
                return True
        except Exception as e:
            print("알림 보내기 실패(%d):" % port, e)
            try:
                s and s.close()
            except Exception:
                pass
    return False


# ---------- 기록 (보드 안에 저장 → 트윈이 그래프로 그림) ----------
class History:
    def __init__(self, name, maxn=120):
        self.fn = "hist_%s.json" % name
        self.topic = BASE + "/history/" + name
        self.maxn = maxn
        try:
            with open(self.fn) as f:
                self.ev = json.load(f)
        except (OSError, ValueError):
            self.ev = []

    def add(self, *ev):
        t = now_s()
        if t is None:              # 시계를 아직 못 맞추면 기록은 건너뜀 (상태 표시는 계속)
            return False
        self.ev.append([t] + list(ev))
        self.ev = self.ev[-self.maxn:]
        try:
            with open(self.fn, "w") as f:
                json.dump(self.ev, f)
        except Exception:
            pass
        return True

    def payload(self, n=40):
        # 한 번에 너무 큰 메시지를 보내면 보드(보안 연결)가 멈출 수 있어서 최근 60개만 보냄
        return {"ev": self.ev[-n:], "t": now_ms()}


def load_json(fn, default):
    try:
        with open(fn) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(fn, data):
    try:
        with open(fn, "w") as f:
            json.dump(data, f)
    except OSError:
        pass


# ---------- MQTT ----------
try:
    from umqtt.simple import MQTTClient
except ImportError:
    print("umqtt.simple 이 없어요 → 1_올리기.bat 을 다시 실행하세요")
    raise


class Link:
    """EMQX Cloud 연결. 끊기면 15초마다 다시 시도하고, 다른 보드가 끊겼는지도 지켜봄"""

    def __init__(self, me, on_msg, subs):
        self.me = me
        self.on_msg = on_msg
        self.subs = subs + [BASE + "/status/+"]
        self.client = None
        self.last_try = None             # 아직 한 번도 시도 안 함
        self.last_ping = time.ticks_ms()
        self.down_since = time.ticks_ms()     # 처음 켜졌을 때는 알림 안 보냄
        self.first = True
        self.status_topic = BASE + "/status/" + me
        # 다른 보드 감시
        self.peer = "trash" if me == "window" else "window"
        self.peer_seen = False
        self.peer_off_since = None
        self.peer_alerted = False

    def _connect(self):
        kw = {}
        if getattr(config, "MQTT_USER", ""):
            kw["user"], kw["password"] = config.MQTT_USER, config.MQTT_PASS
        if getattr(config, "USE_SSL", False):
            try:
                import ssl
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ctx.verify_mode = ssl.CERT_NONE
                kw["ssl"] = ctx
            except (ImportError, AttributeError):
                kw["ssl"] = True
                kw["ssl_params"] = {"server_hostname": config.BROKER}
        cid = ("esp32-%s-%s" % (config.MY_ID, self.me)).encode()
        try:
            c = MQTTClient(cid, config.BROKER, port=config.PORT, keepalive=30, **kw)
        except TypeError:
            kw.pop("ssl_params", None)
            c = MQTTClient(cid, config.BROKER, port=config.PORT, keepalive=30, **kw)
        # 보드가 갑자기 꺼지면 브로커가 대신 "offline" 을 알려 줌 (LWT)
        c.set_last_will(self.status_topic.encode(), b'{"state":"offline"}', True)
        c.set_callback(self._cb)
        gc.collect()
        c.connect()
        try:
            c.sock = _ChunkSock(c.sock)
        except Exception:
            pass
        self.client = c
        self.publish(self.status_topic, {"state": "online"}, retain=True)
        for s in self.subs:
            c.subscribe(s.encode())
        print("MQTT 연결됨 (EMQX Cloud)")

    def ensure(self):
        if self.client:
            return True
        if self.last_try is not None and time.ticks_diff(time.ticks_ms(), self.last_try) < 15000:
            return False
        # 5분 넘게 못 붙으면 보드를 새로 켬 (메모리가 꼬였을 때 제일 확실한 방법)
        if time.ticks_diff(time.ticks_ms(), self.down_since) > 300000:
            print("5분 넘게 연결이 안 돼서 보드를 다시 시작해요")
            import machine
            machine.reset()
        self.last_try = time.ticks_ms()
        try:
            if not wifi(10):
                return False
            if _clock_base is None:
                sync_clock()
            print("클라우드(MQTT) 연결 중…")
            self._connect()
        except Exception as e:
            print("MQTT 연결 실패:", e)
            try:
                self.client and self.client.sock.close()
            except Exception:
                pass
            self.client = None
            gc.collect()
            return False
        # 다시 붙었을 때: 오래 끊겼었다면 휴대폰에 알림
        mins = time.ticks_diff(time.ticks_ms(), self.down_since) // 60000
        if not self.first and mins >= 2:
            notify("%s 다시 연결됨" % NAMES[self.me], "%d분 동안 연결이 끊겼다가 다시 연결됐어요." % mins, "white_check_mark")
        self.first = False
        return True

    def _drop(self, why):
        print("연결 끊김:", why)
        try:
            self.client.sock.close()
        except Exception:
            pass
        self.client = None
        self.down_since = time.ticks_ms()

    def publish(self, topic, data, retain=False):
        if not self.client:
            return False
        try:
            if isinstance(data, dict):
                data.setdefault("src", "esp32")
                t = now_ms()
                if t:
                    data.setdefault("t", t)
                data = json.dumps(data)
            self.client.publish(topic.encode(), data.encode() if isinstance(data, str) else data, retain)
            return True
        except Exception as e:
            self._drop(e)
            return False

    def _cb(self, topic, msg):
        topic = topic.decode()
        if topic.startswith(BASE + "/status/"):
            who = topic.rsplit("/", 1)[-1]
            if who == self.peer:
                self._peer_status(msg)
            return
        try:
            self.on_msg(topic, msg)
        except Exception as e:
            print("메시지 처리 오류:", e)

    def _peer_status(self, msg):
        try:
            st = json.loads(msg).get("state")
        except Exception:
            return
        if st == "online":
            if self.peer_alerted:
                notify("%s 다시 연결됨" % NAMES[self.peer], "다시 신호가 들어와요.", "white_check_mark")
            self.peer_seen, self.peer_off_since, self.peer_alerted = True, None, False
        elif st == "offline" and self.peer_seen and self.peer_off_since is None:
            self.peer_off_since = time.ticks_ms()

    def loop(self):
        """메인 반복문에서 계속 불러 줌: 메시지 받기 + 연결 유지 + 다른 보드 감시"""
        feed()
        maybe_resync()
        if not self.ensure():
            return
        try:
            self.client.check_msg()
            if time.ticks_diff(time.ticks_ms(), self.last_ping) > 10000:
                self.client.ping()
                self.last_ping = time.ticks_ms()
        except Exception as e:
            self._drop(e)
            return
        # 다른 보드가 1분 넘게 offline 이면 휴대폰 알림 (한 번만)
        if (self.peer_off_since is not None and not self.peer_alerted
                and time.ticks_diff(time.ticks_ms(), self.peer_off_since) > PEER_ALERT_MS):
            self.peer_alerted = True
            notify("%s 연결 끊김" % NAMES[self.peer],
                   "1분 넘게 신호가 없어요. 전원(USB)과 핫스팟을 확인해 주세요.", "warning", 4)
