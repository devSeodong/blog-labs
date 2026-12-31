"""실험이 함께 쓰는 도구: 도커 명령 실행, 1초에 20건씩 주문을 넣고 결과를 기록하는 손님."""
import concurrent.futures
import json
import pathlib
import subprocess
import threading
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
RATE = 20
web = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def sh(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True).stdout.strip()


def remove(*names):
    subprocess.run(["docker", "rm", "-f", *names], capture_output=True)


def ask(url, timeout=1.0):
    """(성공 여부, 응답) 을 돌려줍니다. 1초 안에 200이 오지 않으면 실패입니다."""
    try:
        return True, web.open(url, timeout=timeout).read().decode().strip()
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:  # 연결 거부, 시간 초과, 연결 끊김
        return False, type(e).__name__


def wait_ok(url, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if ask(url)[0]:
            return
        time.sleep(0.02)
    raise TimeoutError(url)


class Customers:
    """정해진 간격으로 주문을 넣습니다. 앞 주문이 막혀도 다음 주문은 제시간에 나갑니다."""

    def __init__(self, url):
        self.url, self.rows, self.start = url, [], time.time()
        self.stop_flag = threading.Event()
        self.pool = concurrent.futures.ThreadPoolExecutor(60)
        self.thread = threading.Thread(target=self._loop)
        self.thread.start()

    def _one(self, t):
        ok, text = ask(self.url)
        self.rows.append((round(t, 2), ok, text))

    def _loop(self):
        n = 0
        while not self.stop_flag.is_set():
            self.pool.submit(self._one, time.time() - self.start)
            n += 1
            time.sleep(max(0, self.start + n / RATE - time.time()))

    def now(self):
        return round(time.time() - self.start, 2)

    def finish(self):
        self.stop_flag.set()
        self.thread.join()
        self.pool.shutdown()
        self.rows.sort()
        failed = [t for t, ok, _ in self.rows if not ok]
        return {"orders": len(self.rows), "failed": len(failed),
                "first_fail": failed[0] if failed else None, "last_fail": failed[-1] if failed else None,
                "per_second_failed": [sum(int(t) == s and not ok for t, ok, _ in self.rows)
                                      for s in range(int(self.rows[-1][0]) + 1)]}

    def answered_by(self, since=0.0):
        count = {}
        for t, ok, text in self.rows:
            if ok and t >= since:
                count[text] = count.get(text, 0) + 1
        return count


def save(name, data):
    out = HERE / "results" / f"{name}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(out.read_text())
