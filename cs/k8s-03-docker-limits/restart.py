"""실험 1. 주문 컨테이너가 종료되거나 멈췄을 때 Docker가 다시 켜 주는지 확인합니다.

python3 restart.py   (약 40초)
"""
import concurrent.futures
import time

from common import Customers, ask, remove, save, sh, wait_ok

CASES = {  # 이름: (포트, 재시작 정책, 고장 종류)
    "no-policy-crash": (18301, "no", "crash"),
    "always-crash": (18302, "always", "crash"),
    "always-hang": (18303, "always", "hang"),
}


def one(name):
    port, policy, fault = CASES[name]
    url = f"http://127.0.0.1:{port}/"
    remove(name)
    sh("docker", "run", "-d", "--name", name, "--restart", policy, "-e", "WARMUP=1", "-p", f"127.0.0.1:{port}:8080", "lab-order")
    wait_ok(url)
    time.sleep(12)  # 재시작 정책은 컨테이너가 10초 이상 떠 있은 뒤부터 적용됩니다
    customers = Customers(url)
    time.sleep(3)
    ask(url + fault)
    time.sleep(17)
    state = sh("docker", "inspect", "-f", "{{.State.Status}} {{.State.Health.Status}} restarts={{.RestartCount}}", name)
    result = customers.finish() | {"state_after": state}
    remove(name)
    return result


sh("docker", "build", "-q", "-t", "lab-order", "app")
with concurrent.futures.ThreadPoolExecutor() as pool:
    save("restart", dict(zip(CASES, pool.map(one, CASES))))
