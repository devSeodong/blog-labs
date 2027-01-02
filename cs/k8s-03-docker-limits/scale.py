"""실험 2. 주문 컨테이너를 하나 더 켜면 손님의 주문이 새 컨테이너로 가는지 확인합니다.

python3 scale.py   (약 15초)
"""
import time

from common import Customers, remove, save, sh
from proxy import NAMES, URL, start_proxy, start_order, write_config

remove("front", *NAMES)
sh("docker", "network", "create", "lab-net", check=False)
for name in NAMES[:2]:
    start_order(name)
start_proxy(NAMES[:2])

customers = Customers(URL)
time.sleep(4)
start_order(NAMES[2])
added = customers.now()
time.sleep(5)
edited = customers.now()
write_config(NAMES)
time.sleep(1)
applied = customers.now()
time.sleep(5)
result = customers.finish()

ids = {sh("docker", "inspect", "-f", "{{.Config.Hostname}}", n): n for n in NAMES}


def share(start, end):
    count = dict.fromkeys(NAMES, 0)
    for t, ok, text in customers.rows:
        if ok and start <= t < end:
            count[ids[text.split()[1]]] += 1
    return count


save("scale", {"third_started_at": added, "before_config_edit": share(added, edited),
               "after_config_edit": share(applied, 1e9), "failed": result["failed"]})
remove("front", *NAMES)
