"""가상 서버 한 대의 커널을 일부러 멈추고, 누가 함께 멈추는지 1초마다 확인합니다.

가상 서버 1: 컨테이너 3개(쇼핑몰, 관리자, 배치), 가상 서버 2: 배치 프로그램 1개
버려도 되는 가상 서버에만 쓰시기 바랍니다. 준비 방법은 README에 있습니다.

python3 crash.py "<가상 서버 1에 들어가는 ssh 명령>" shop=18381 admin=18382 batch=18383 other=18282
"""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

SSH = sys.argv[1]
PORTS = {k: int(v) for k, v in (a.split("=") for a in sys.argv[2:])}
CRASH_AT, END = 5, 20
web = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def alive(port):
    try:
        return web.open(f"http://127.0.0.1:{port}/", timeout=1).status == 200
    except OSError:
        return False


rows, crashed, start = [], None, time.time()
while (now := time.time() - start) < END:
    if crashed is None and now >= CRASH_AT:
        # sysrq의 c는 커널 패닉을 일으키는 시험용 명령입니다.
        subprocess.Popen(f"{SSH} 'echo 1 > /proc/sys/kernel/sysrq; echo c > /proc/sysrq-trigger'", shell=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        crashed = round(now, 1)
    rows.append({"t": round(now, 1), **{name: alive(port) for name, port in PORTS.items()}})
    print(rows[-1], flush=True)
    time.sleep(1)
out = pathlib.Path(__file__).resolve().parent / "results/crash.json"
out.write_text(json.dumps({"crash_at": crashed, "rows": rows}, ensure_ascii=False, indent=1) + "\n")
