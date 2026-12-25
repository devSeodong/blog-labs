"""감시 프로그램이 1초마다 확인할 때, 배치가 그 사이에 메모리를 얼마나 가져가는지 잽니다.

메모리를 모자라게 만들지 않으므로 그룹이나 root 권한이 필요 없습니다. 여유 메모리 2GB면 됩니다.
배치는 작업 프로세스 8개로 평소 200MB를 쓰다가 1,300MB를 한꺼번에 더 요구합니다. 감시 기준은 300MB입니다.
python3 watch_race.py
"""
import json
import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVERY, OVER, TRIES = 1.0, 300, 10


def family(pid):
    kids = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
    return [pid, *map(int, kids)]


def used(pid):
    # 여러 프로세스가 함께 쓰는 메모리를 겹쳐 세지 않으려고 RSS 대신 PSS를 읽습니다
    for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
        if line.startswith("Pss:"):
            return int(line.split()[1]) // 1024
    return 0


random.seed(1)
rows = []
for n in range(TRIES):
    p = subprocess.Popen([sys.executable, str(HERE / "app.py"), "burst", "8", "200", "1300"])
    time.sleep(random.random())  # 감시 주기와 배치가 폭주하는 순간은 서로 맞춰져 있지 않습니다
    while (seen := sum(map(used, family(p.pid)))) <= OVER:
        time.sleep(EVERY)
    for pid in family(p.pid):
        os.kill(pid, signal.SIGKILL)
    p.wait()
    rows.append(seen)
    print(f"{n + 1:2}번째: 300MB를 넘은 것을 알아챘을 때 배치의 메모리 {seen}MB")
print(f"900MB(남아 있던 메모리)를 이미 넘긴 경우: {sum(r > 900 for r in rows)}/{TRIES}")
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/watch_race.json").write_text(json.dumps({"every_sec": EVERY, "over_mb": OVER, "seen_mb": rows}))
