"""실험 4. 서버 두 대 중 한 대가 고장 나거나 연락이 끊겼을 때를 봅니다.

python3 servers.py   (약 2분 30초)

서버는 Docker가 따로 도는 컨테이너(docker:dind)로 흉내 냅니다. 서버마다 네트워크가 두 개입니다.
  front  손님이 쓰는 길        mgmt  관리 스크립트가 서버를 확인하는 길

alone    서버 1의 전원을 끔. 재시작 정책은 always, 관리 스크립트 없음
watcher  서버 1의 전원을 끔. 2초마다 확인하는 관리 스크립트가 서버 2에 다시 켬
split    서버 1은 멀쩡한데 관리하는 길만 끊김. 같은 관리 스크립트 사용
"""
import subprocess
import threading
import time

from common import Customers, ask, remove, save, sh, wait_ok

SERVERS = ["server-1", "server-2"]


def ip(server, net):
    return sh("docker", "inspect", "-f", '{{(index .NetworkSettings.Networks "%s").IPAddress}}' % net, server)


def on(server, *args):
    """서버 안의 Docker에 명령합니다."""
    return sh("docker", "exec", server, "docker", *args)


def boot():
    remove(*SERVERS)
    for net in ("front", "mgmt"):
        sh("docker", "network", "create", f"lab-{net}", check=False)
    for s in SERVERS:
        sh("docker", "run", "-d", "--privileged", "--name", s, "--network", "lab-front", "-e", "DOCKER_TLS_CERTDIR=", "docker:dind")
        sh("docker", "network", "connect", "lab-mgmt", s)
    for s in SERVERS:
        while subprocess.run(["docker", "exec", s, "docker", "info"], capture_output=True).returncode:
            time.sleep(0.5)
        subprocess.run(f"docker save lab-order | docker exec -i {s} docker load", shell=True, check=True, capture_output=True)


def start_order(server):
    on(server, "run", "-d", "--name", "order", "--restart", "always", "-e", f"VERSION={server}", "-p", "8080:8080", "lab-order")


class Watcher(threading.Thread):
    """2초마다 관리하는 길로 서버 1을 확인하고, 2번 연속 실패하면 서버 2에 주문 컨테이너를 켭니다."""

    def __init__(self, customers):
        super().__init__(daemon=True)
        self.customers, self.target, self.moved_at = customers, ip("server-1", "lab-mgmt"), None

    def run(self):
        misses = 0
        while misses < 2:
            time.sleep(2)
            misses = 0 if ask(f"http://{self.target}:8080/")[0] else misses + 1
        start_order("server-2")
        self.moved_at = self.customers.now()


def scenario(fault, watch):
    boot()
    start_order("server-1")
    front = [f"http://{ip(s, 'lab-front')}:8080/" for s in SERVERS]
    wait_ok(front[0])
    time.sleep(12)
    customers = Customers(front[0])
    watcher = Watcher(customers)
    if watch:
        watcher.start()
    time.sleep(3)
    broke = customers.now()
    if fault == "power":
        sh("docker", "kill", "server-1")
    else:
        sh("docker", "network", "disconnect", "lab-mgmt", "server-1")
    time.sleep(12)
    result = customers.finish()
    alive = {s: ask(u)[0] for s, u in zip(SERVERS, front)}
    remove(*SERVERS)
    return {"broke_at": broke, "moved_at": watcher.moved_at, "order_alive_on": alive,
            "old_address_failed": result["failed"], "old_address_orders": result["orders"]}


save("servers", {"alone": scenario("power", False), "watcher": scenario("power", True), "split": scenario("mgmt", True)})
