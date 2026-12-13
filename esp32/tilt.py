# 기울기로 "창문 열림"과 "쓰레기 양(%)"을 판단하는 부분
# (센서 없이 컴퓨터에서도 시험할 수 있게 계산만 따로 모아 둠)
import math


def angle_between(a, b):
    """두 중력 방향 사이의 각도(도). 기준(닫힘)에서 얼마나 기울었는지."""
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    la = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)
    lb = math.sqrt(b[0] ** 2 + b[1] ** 2 + b[2] ** 2)
    if la == 0 or lb == 0:
        return 0.0
    c = max(-1.0, min(1.0, dot / (la * lb)))
    return math.acos(c) * 180 / math.pi


class Smoother:
    """값을 부드럽게 (떨림 제거). k가 작을수록 더 부드러움."""
    def __init__(self, k=0.2):
        self.k = k
        self.v = None

    def add(self, vec):
        if self.v is None:
            self.v = list(vec)
        else:
            self.v = [p + (n - p) * self.k for p, n in zip(self.v, vec)]
        return self.v


class WindowTracker:
    """기준에서 open_deg 이상 기울어진 채 hold_ms가 지나면 열림, (open_deg-3) 아래로 hold_ms면 닫힘"""
    def __init__(self, open_deg=6, hold_ms=1500, margin=3):
        self.open_deg = open_deg
        self.close_deg = open_deg - margin
        self.hold_ms = hold_ms
        self.is_open = False
        self._cand = None
        self._since = 0

    def update(self, angle, now_ms):
        want = angle > self.close_deg if self.is_open else angle >= self.open_deg
        if want != self.is_open:
            if self._cand != want:
                self._cand, self._since = want, now_ms
            elif now_ms - self._since >= self.hold_ms:
                self.is_open, self._cand = want, None
                return True            # 상태가 바뀜
        else:
            self._cand = None
        return False


def _median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def thresholds(empty, full):
    """보정 기록 → (빈 통 기준, 가득 기준)
    한두 번 잘못 민 값(예: 꽉 찬 통인데 108°) 때문에 기준이 망가지지 않게,
    두 묶음의 가운데 값 사이를 기준으로 '꽉 찬 통다운' 값만 골라서 그중 최대 + 3°."""
    e_mid, f_mid = _median(empty), _median(full)
    cut = (e_mid + f_mid) / 2
    full_ok = [x for x in full if x < cut] or full
    out = [x for x in full if x >= cut]
    return round(e_mid, 1), round(max(full_ok) + 3, 1), out


LEVELS = ["여유 있음", "여유 있음", "여유 있음", "여유 있음", "가득 · 비워 주세요"]   # 0 = 여유, 4 = 가득 (중간 단계 안 씀)


class LidTracker:
    """흔들 뚜껑 쓰레기통 → 채움 단계(0~4)
    뚜껑 판을 밀면 기울었다 돌아옴 → 한 번 밀 때 가장 많이 기운 각도(peak)를 잰다.
    쓰레기가 많을수록 판이 쓰레기에 막혀 덜 기울어짐.
    한 번 약하게 민 것 때문에 '가득'이 되지 않도록:
      1) 아주 살짝 건드린 것(min_push 아래)은 양 계산에 안 넣음 (사용 기록만)
      0) 빈 통만큼 크게 한 번 열리면 → 바로 '비어 있음' (비웠어요 버튼 안 눌러도 됨)
      2) 단계 = 최근 recent번 밀기 중 '가장 크게 열린' 값으로 계산 → 한 번이라도 크게 열리면 자리가 있는 것
      3) '가득'은 full_votes번 연속으로 full_peak 이하로만 열릴 때만 (중간에 크게 열리면 다시 셈)
      4) 판이 쓰레기에 걸려 떠 있는 것(prop)은 '가득 의심' 1표로만 셈
    """
    def __init__(self, empty_peak=80.0, full_peak=25.0, move_deg=8.0, rest_deg=4.0, rest_ms=800,
                 recent=3, full_votes=2, prop_deg=12.0, prop_ms=8000, window_ms=86400000):
        self.empty_peak = empty_peak
        self.full_peak = full_peak
        self.min_push = min(15.0, full_peak * 0.6)
        self.move_deg = move_deg
        self.rest_deg = rest_deg
        self.rest_ms = rest_ms
        self.recent = recent
        self.full_votes = full_votes
        self.prop_deg = prop_deg
        self.prop_ms = prop_ms
        self.window_ms = window_ms
        self.pushes = []          # [(peak, 시각ms)]  양 계산에 쓰는 밀기만
        self.votes = 0            # '가득' 연속 표
        self.level = 0
        self.moving = False
        self.peak = 0.0
        self._rest_since = None
        self._prop_since = None

    @property
    def percent(self):            # 예전 화면 호환용 (단계 × 25)
        return self.level * 25

    def level_from_peak(self, peak):
        span = self.empty_peak - self.full_peak
        if span <= 0:
            return 0
        r = (self.empty_peak - peak) / span      # 0 = 빈 통만큼 열림, 1 = 가득 찬 만큼만 열림
        if r < 0.25:
            return 0
        if r < 0.5:
            return 1
        if r < 0.75:
            return 2
        return 3

    def reset(self):
        self.pushes, self.votes, self.level = [], 0, 0

    def update(self, angle, now_ms):
        """새 각도를 넣으면, 한 번의 밀기가 끝났을 때 결과 dict를 돌려줌 (아니면 None)"""
        if not self.moving:
            if angle >= self.move_deg:
                self.moving, self.peak, self._rest_since, self._prop_since = True, angle, None, None
            return None
        if angle > self.peak:
            self.peak = angle
        if angle <= self.rest_deg:
            if self._rest_since is None:
                self._rest_since = now_ms
            elif now_ms - self._rest_since >= self.rest_ms:
                return self._finish(now_ms, False)
        else:
            self._rest_since = None
            if angle >= self.prop_deg:
                if self._prop_since is None:
                    self._prop_since = now_ms
                elif now_ms - self._prop_since >= self.prop_ms:
                    return self._finish(now_ms, True)
            else:
                self._prop_since = None
        return None

    def _finish(self, now_ms, stuck):
        """두 상태만: 0 여유 있음 / 4 가득
        - 여유일 때: full_votes번 연속으로 full_peak 이하로만 열리면(또는 걸려서 떠 있으면) → 가득
                    중간에 full_peak보다 더 열리면 표 초기화
        - 가득일 때: 한 번이라도 '빈 통처럼' 크게 열리면(가득 기준과 빈 통 기준의 중간 이상) → 비운 걸로 보고 여유"""
        self.moving = False
        peak = round(self.peak, 1)
        if peak < self.min_push and not stuck:
            return {"peak": peak, "level": self.level, "counted": False, "stuck": False, "emptied": False}
        self.pushes = (self.pushes + [(peak, now_ms)])[-self.recent:]
        emptied = False
        if self.level == 4:
            if not stuck and peak >= (self.empty_peak + self.full_peak) / 2:
                self.level, self.votes, emptied = 0, 0, True
        elif stuck or peak <= self.full_peak:
            self.votes += 1
            if self.votes >= self.full_votes:
                self.level = 4
        else:
            self.votes = 0
        return {"peak": peak, "level": self.level, "counted": True, "stuck": stuck,
                "votes": self.votes, "emptied": emptied}
