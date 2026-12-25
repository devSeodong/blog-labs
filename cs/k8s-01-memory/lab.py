"""서버 한 대에 쇼핑몰, 관리자, 배치를 함께 띄우고 배치의 메모리를 새게 만드는 실험.

16GB 서버를 10분의 1로 줄였습니다. 서버 1,600MB, 쇼핑몰 400MB, 관리자 300MB, 배치 200MB.
리눅스(cgroup v2)에서 root로 실행합니다. 기본값은 '서버' 역할을 하는 그룹을 만들어 그 안에서만
메모리를 모자라게 하므로, 컴퓨터 전체의 메모리는 건드리지 않습니다.

python3 lab.py                  전부
python3 lab.py single workers   골라서
python3 lab.py --whole-machine  그룹 없이 컴퓨터 전체 메모리로 (버려도 되는 가상 서버에서만)
"""
import json
import os
import resource
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("/sys/fs/cgroup")
WHOLE = "--whole-machine" in sys.argv
SERVER, SHOP, ADMIN, BATCH = 1600, 400, 300, 200
MB = 1024 * 1024
WATCH = 40  # 한 상황을 지켜보는 최대 시간(초)


def put(path, value):
    Path(path).write_text(str(value))


def prepare():
    """'서버' 그룹과 그 아래 shop, admin, batch 그룹을 만듭니다."""
    put(ROOT / "cgroup.subtree_control", "+memory")
    base = ROOT / "lab-server"
    base.mkdir(exist_ok=True)
    put(base / "cgroup.subtree_control", "+memory")
    put(base / "memory.max", "max" if WHOLE else SERVER * MB)
    if (base / "memory.swap.max").exists():
        put(base / "memory.swap.max", 0)
    for name in ("shop", "admin", "batch"):
        (base / name).mkdir(exist_ok=True)
        put(base / name / "memory.max", "max")
        put(base / name / "memory.oom.group", 0)
    return base


def start(base, name, args, adj=0, address_mb=None):
    def before():
        os.setsid()
        put(base / name / "cgroup.procs", os.getpid())
        put("/proc/self/oom_score_adj", adj)
        if address_mb:
            resource.setrlimit(resource.RLIMIT_AS, (address_mb * MB, address_mb * MB))
    return subprocess.Popen([sys.executable, str(HERE / "app.py"), *map(str, args)],
                            preexec_fn=before, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def answers(port):
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=2).status == 200
    except OSError:
        return False


def pids(base, name):
    return [int(p) for p in (base / name / "cgroup.procs").read_text().split()]


def used(base, name):
    return int((base / name / "memory.current").read_text()) // MB


def killed(base, name):
    for line in (base / name / "memory.events").read_text().splitlines():
        if line.startswith("oom_kill "):
            return int(line.split()[1])


def run(key, title, batch, shop_adj=0, address_mb=None, limit=None, together=False, watcher=None):
    base = prepare()
    if limit:
        put(base / "batch/memory.max", limit * MB)
        put(base / "batch/memory.oom.group", int(together))
    before = {n: killed(base, n) for n in ("shop", "admin", "batch")}
    procs = [start(base, "shop", ["web", 18080, SHOP], shop_adj), start(base, "admin", ["web", 18081, ADMIN])]
    while not (answers(18080) and answers(18081)):
        time.sleep(0.2)
    procs.append(start(base, "batch", batch, address_mb=address_mb))
    t0, log, dead, fails, asks = time.time(), [], {}, 0, 0
    next_watch = t0
    while time.time() - t0 < WATCH:
        now = round(time.time() - t0, 1)
        for name in ("shop", "admin", "batch"):
            n = killed(base, name) - before[name]
            if n and name not in dead:
                dead[name] = now
        if "shop" not in dead:
            asks += 1
            fails += not answers(18080)
        log.append([now, *(used(base, n) for n in ("shop", "admin", "batch")), len(pids(base, "batch"))])
        if watcher and time.time() >= next_watch:
            next_watch += watcher["every"]
            if used(base, "batch") > watcher["over"]:
                for p in pids(base, "batch"):
                    os.kill(p, signal.SIGKILL)
                dead["batch(감시 프로그램)"] = now
        if now > 2 and procs[2].poll() is not None and not pids(base, "batch"):
            break
        time.sleep(0.1)
    result = {
        "title": title, "batch": batch,
        "killed": {n: killed(base, n) - before[n] for n in ("shop", "admin", "batch")},
        "first_kill_at": dead, "shop_alive": answers(18080), "admin_alive": answers(18081),
        "batch_left": len(pids(base, "batch")), "shop_requests": asks, "shop_failures": fails,
        "peak_batch_mb": max(r[3] for r in log), "timeline": log,
    }
    for name in ("shop", "admin", "batch"):
        for p in pids(base, name):
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for p in procs:
        p.wait()
    time.sleep(0.5)
    print(f"\n[{key}] {title}")
    print("  OOM Killer가 종료한 수 :", "  ".join(f"{n} {c}" for n, c in result["killed"].items()))
    print("  처음 종료된 시각(초)   :", dead or "없음")
    print(f"  끝난 뒤 응답           : 쇼핑몰 {'O' if result['shop_alive'] else 'X'}  관리자 {'O' if result['admin_alive'] else 'X'}")
    print(f"  배치가 가장 많이 쓴 양 : {result['peak_batch_mb']}MB", flush=True)
    return result


WORKERS = ["workers", 8, BATCH, 160]
CASES = {
    "single": dict(title="배치가 프로세스 하나로 새는 경우", batch=["leak", BATCH, 160]),
    "workers": dict(title="배치가 작업 프로세스 8개로 새는 경우", batch=WORKERS),
    "ulimit": dict(title="설계 1. 배치 프로세스마다 주소 공간 300MB 제한", batch=WORKERS, address_mb=300),
    "adj": dict(title="설계 2. 쇼핑몰은 종료 대상에서 제외", batch=WORKERS, shop_adj=-1000),
    "watch": dict(title="설계 3. 1초마다 감시, 천천히 새는 배치", batch=WORKERS, watcher={"every": 1, "over": 300}),
    "group": dict(title="설계 4. 배치 묶음 전체에 300MB 한도", batch=WORKERS, limit=300, together=True),
    "group-burst": dict(title="설계 4. 배치 묶음 300MB, 한꺼번에 잡는 배치", batch=["burst", 8, BATCH, 1300], limit=300, together=True),
    "too-big": dict(title="배치 묶음 한도를 1,200MB로 잡은 경우", batch=WORKERS, limit=1200, together=True),
}


def look_inside():
    """메모리 한도가 걸린 그룹 안의 프로그램이 무엇을 볼 수 있는지 확인합니다."""
    base = prepare()
    put(base / "batch/memory.max", 300 * MB)
    code = ("import os,socket\n"
            "m=[l.split()[1] for l in open('/proc/meminfo') if l.startswith('MemTotal')][0]\n"
            "names=[open(f'/proc/{p}/comm').read().strip() for p in os.listdir('/proc') if p.isdigit()]\n"
            "s=socket.socket()\n"
            "try:\n s.bind(('127.0.0.1',18080)); r='사용 가능'\n"
            "except OSError as e: r=str(e)\n"
            "print(int(m)//1024, len(names), r, sep='|')")
    shop = start(base, "shop", ["web", 18080, 50])
    while not answers(18080):
        time.sleep(0.1)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         preexec_fn=lambda: put(base / "batch/cgroup.procs", os.getpid())).stdout.strip().split("|")
    shop.kill(), shop.wait()
    print("\n[inside] 한도 300MB인 배치 묶음 안에서 본 서버")
    print(f"  보이는 전체 메모리 : {out[0]}MB\n  보이는 프로세스 수 : {out[1]}개\n  쇼핑몰이 쓰는 18080번 포트 : {out[2]}")
    return {"mem_total_mb": int(out[0]), "processes": int(out[1]), "port": out[2]}


if __name__ == "__main__":
    put("/proc/self/oom_score_adj", -1000)  # 지켜보는 프로그램은 종료되지 않게
    want = [a for a in sys.argv[1:] if not a.startswith("--")] or [*CASES, "inside"]
    path = HERE / "results" / ("whole-machine.json" if WHOLE else "results.json")
    path.parent.mkdir(exist_ok=True)
    saved = json.loads(path.read_text()) if path.exists() else {}
    saved["env"] = {"kernel": os.uname().release, "python": sys.version.split()[0],
                    "mem_total_mb": int(Path("/proc/meminfo").read_text().split()[1]) // 1024, "whole_machine": WHOLE}
    print("환경:", saved["env"])
    for key in want:
        saved[key] = look_inside() if key == "inside" else run(key, **CASES[key])
        path.write_text(json.dumps(saved, ensure_ascii=False, indent=1))
