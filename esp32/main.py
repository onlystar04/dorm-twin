# 보드가 켜지면 자동으로 실행되는 파일
#   role.txt 에 적힌 역할대로: window = 창문(자석 스위치) / trash = 쓰레기통(MPU6050)
#   예상 못 한 오류로 멈추면 10초 뒤 보드를 스스로 다시 켜서 → 다시 클라우드에 붙음
import time, machine, sys
import core

try:
    if core.role() == "window":
        import window_app as app
    else:
        import trash_app as app
    app.run()
except KeyboardInterrupt:
    print("컴퓨터에서 멈췄어요 (bat 실행 중). 끝나면 보드가 다시 시작돼요.")
except Exception as e:
    sys.print_exception(e)
    print("문제가 생겨서 10초 뒤 보드를 다시 시작해요")
    time.sleep(10)
    machine.reset()
