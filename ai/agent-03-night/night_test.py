"""AI Agent 뚜껑 열기 3편 실험 A, B. 실행: python night_test.py → results.json (약 1분, 외부 라이브러리 없음)

A  문서 20개를 처리하는 작업자를 밤사이 세 번 강제 종료하고 다시 시작합니다. 처음부터 다시 하기 / 저장한 데부터 이어서 하기
B  알림 10개를 보내는 작업자를 알림마다 세 자리(시작 전, 사이, 끝난 뒤)에서 한 번씩 강제 종료하고 다시 시작합니다.
"""
import json
import random
import shutil
import statistics
import subprocess
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RUN = Path("_run")
WAYS = ("보내고 기록", "기록하고 보내기", "번호를 붙여 보내기")


def night(seed, how):
    """작업자를 켜고, 정한 시간이 지나면 강제 종료하고, 다시 켭니다. 네 번째에는 끝날 때까지 둡니다."""
    folder = RUN / f"A{seed}{how}"
    folder.mkdir(parents=True)
    rng = random.Random(seed)
    kills = [round(rng.uniform(0.15, 0.6), 3) for _ in range(3)]
    killed = 0
    for limit in kills + [None]:
        p = subprocess.Popen([sys.executable, "worker.py", str(folder), how])
        try:
            p.wait(limit)
            break
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            killed += 1
    calls = Counter((folder / "calls.log").read_text().split())
    return {"seed": seed, "how": how, "kills": kills, "killed": killed, "calls": sum(calls.values()),
            "again": sum(calls.values()) - 20, "docs": len(json.loads((folder / "report.json").read_text()))}


class Phone(BaseHTTPRequestHandler):
    """알림을 받는 쪽. 고유 번호(key)가 있고 이미 받은 번호이면 화면에 다시 띄우지 않습니다."""
    shown, keys = [], set()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = body.get("key")
        if key is None or key not in Phone.keys:
            Phone.shown.append(body["text"])
            Phone.keys.add(key)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *a):
        pass


def notices():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Phone)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, rows = f"http://127.0.0.1:{server.server_port}/", []
    for how in WAYS:
        for i in range(1, 11):
            for where in ("시작 전", "사이", "끝난 뒤"):
                folder = RUN / f"B{how}{i}{where}"
                folder.mkdir(parents=True)
                Phone.shown, Phone.keys = [], set()
                cmd = [sys.executable, "notifier.py", str(folder), url, how]
                assert subprocess.run(cmd + [str(i), where]).returncode == -9
                assert subprocess.run(cmd).returncode == 0
                got = Counter(Phone.shown)
                rows.append({"how": how, "at": i, "where": where, "twice": sum(v > 1 for v in got.values()), "lost": 10 - len(got)})
    server.shutdown()
    return rows


if __name__ == "__main__":
    shutil.rmtree(RUN, ignore_errors=True)
    with ThreadPoolExecutor(4) as pool:
        a = list(pool.map(lambda x: night(*x), [(s, h) for s in range(30) for h in ("처음부터", "이어서")]))
    b = notices()
    shutil.rmtree(RUN)
    Path("results.json").write_text(json.dumps({"A": a, "B": b}, ensure_ascii=False, indent=1))
    for how in ("처음부터", "이어서"):
        r = [x for x in a if x["how"] == how]
        c = [x["calls"] for x in r]
        print(f"A {how}: 호출 중앙값 {statistics.median(c):g}번 (최소 {min(c)}, 최대 {max(c)}), 다시 한 호출 중앙값 {statistics.median(x['again'] for x in r):g}, 끝낸 문서 {set(x['docs'] for x in r)}, 꺼진 횟수 {dict(Counter(x['killed'] for x in r))}")
    for how in WAYS:
        for where in ("시작 전", "사이", "끝난 뒤"):
            r = [x for x in b if x["how"] == how and x["where"] == where]
            print(f"B {how} / {where}: 10번 중 중복 {sum(x['twice'] > 0 for x in r)}번, 누락 {sum(x['lost'] > 0 for x in r)}번")
