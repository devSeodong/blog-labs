"""실험 3. 손님이 주문하는 동안 v1을 v2로 바꿉니다. v2는 켜진 뒤 주문을 받기까지 3초가 걸립니다.

python3 deploy.py   (약 90초)

swap     하나뿐인 컨테이너를 끄고 새로 켜기
rolling  3개를 하나씩: Nginx에서 빼고, 새로 켜고, 응답을 확인한 뒤 다시 넣기
guarded  rolling과 같지만 v2에 버그가 있어 모든 주문이 실패. 확인에 실패하면 그 자리에서 멈춤
blind    rolling과 같지만 응답을 확인하지 않음. v2에 같은 버그가 있음
"""
import time

from common import Customers, remove, save, sh
from proxy import NAMES, URL, start_order, start_proxy, write_config


def run(names, change):
    remove("front", *NAMES)
    sh("docker", "network", "create", "lab-net", check=False)
    for name in names:
        start_order(name)
    start_proxy(names)
    customers = Customers(URL)
    time.sleep(3)
    began = customers.now()
    change()
    ended = customers.now()
    time.sleep(4)
    result = customers.finish()
    answers = {}
    for text, n in customers.answered_by().items():
        answers[text.split()[0]] = answers.get(text.split()[0], 0) + n
    remove("front", *NAMES)
    return result | {"began": began, "ended": ended, "answered_by_version": answers}


def swap():
    remove("order-1")
    start_order("order-1", "v2", warmup=3)
    write_config(["order-1"])  # 새 컨테이너의 주소를 다시 읽게 합니다


def one_by_one(check, broken):
    for name in NAMES:
        write_config([n for n in NAMES if n != name])
        time.sleep(1)  # 받고 있던 주문을 마칠 시간
        remove(name)
        try:
            start_order(name, "v2", warmup=3, broken=broken, wait=check)
        except TimeoutError:
            return  # Nginx에서 빠진 채로 두고 배포를 멈춥니다. 나머지는 v1 그대로입니다
        if not check:
            time.sleep(4)
        write_config(NAMES)


save("deploy", {"swap": run(NAMES[:1], swap),
                "rolling": run(NAMES, lambda: one_by_one(check=True, broken=False)),
                "guarded": run(NAMES, lambda: one_by_one(check=True, broken=True)),
                "blind": run(NAMES, lambda: one_by_one(check=False, broken=True))})
