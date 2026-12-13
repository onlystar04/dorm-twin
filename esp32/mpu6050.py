# MPU6050 가속도 센서 읽기 (필요한 것만 들어 있는 짧은 버전)
#   선이 살짝 흔들려 한 번 못 읽어도 멈추지 않게, 몇 번 다시 읽고 안 되면 센서를 다시 깨움
import struct, time


class MPU6050:
    def __init__(self, i2c, addr=0x68):
        self.i2c = i2c
        self.addr = addr
        self.fails = 0
        self._find()
        self._wake()

    def _find(self):
        found = self.i2c.scan()
        if self.addr in found:
            return
        if 0x69 in found:
            self.addr = 0x69          # AD0 핀이 3.3V에 연결된 경우
        elif 0x68 in found:
            self.addr = 0x68
        else:
            raise OSError("MPU6050을 못 찾았어요. 선 연결(SDA·SCL·VCC·GND)을 확인하세요. 찾은 주소: %s" % found)

    def _wake(self):
        self.i2c.writeto_mem(self.addr, 0x6B, b"\x00")   # 잠자기 모드 끄기
        time.sleep_ms(50)
        self.i2c.writeto_mem(self.addr, 0x1C, b"\x00")   # 가속도 범위 ±2g
        self.i2c.writeto_mem(self.addr, 0x1A, b"\x03")   # 센서 안의 저역 필터 켜기 (떨림 줄이기)

    def accel(self):
        """중력 방향 (x, y, z), 단위 g"""
        for i in range(5):
            try:
                raw = self.i2c.readfrom_mem(self.addr, 0x3B, 6)
                ax, ay, az = struct.unpack(">hhh", raw)
                return (ax / 16384, ay / 16384, az / 16384)
            except OSError:
                self.fails += 1
                time.sleep_ms(20)
                if i == 2:
                    try:
                        self._find(); self._wake()
                    except OSError:
                        pass
        raise OSError("MPU6050 읽기가 계속 실패해요 → 선 4개가 꽉 꽂혔는지(특히 SDA·SCL) 확인하세요")
