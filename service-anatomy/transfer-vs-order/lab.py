"""답이 오지 않는 송금과 주문 실험. 파이썬 기본 라이브러리만 씁니다.

python lab.py          # 은행 4가지 + 쇼핑몰 4가지 (약 1분)
python lab.py bank     # 은행만
python lab.py shop     # 쇼핑몰만

회사마다 데이터베이스 파일이 따로 있고, 회사끼리는 HTTP로만 통신합니다.
300건 가운데 60건은 1초 안에 답이 오지 않게 만듭니다. 보낸 쪽은 세 경우를 구분할 수 없습니다.
  lost_request  20건  요청이 상대에게 닿지 않음
  lost_response 20건  상대가 처리했지만 답이 사라짐
  late          20건  상대가 2.5초 뒤에야 처리함
"""
import json, os, random, sqlite3, sys, tempfile, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

N, AMOUNT, TIMEOUT, LATE = 300, 100_000, 1.0, 2.5
FAULTS = ["lost_request"] * 20 + ["lost_response"] * 20 + ["late"] * 20 + ["ok"] * (N - 60)
random.Random(7).shuffle(FAULTS)


class DB:
    """회사 하나의 데이터베이스. 다른 회사의 것과 한 트랜잭션으로 묶을 수 없습니다."""

    def __init__(self, path, schema):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.conn.executescript(schema)

    def tx(self, fn):
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                result = fn(self.conn)
                self.conn.execute("COMMIT")
                return result
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

    def one(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args).fetchone()[0]


# ---------- 상대 회사: 받는 은행이나 결제 대행사(PG) ----------
class Partner:
    """돈을 옮기는 요청을 받는 회사. 처리한 일은 done에 한 줄씩 남깁니다."""

    def __init__(self, path, dedupe, remember_cancel):
        self.db = DB(path, """
            CREATE TABLE done(seq INTEGER PRIMARY KEY, id TEXT, amount INT);
            CREATE TABLE canceled(id TEXT PRIMARY KEY);""")
        self.dedupe, self.remember_cancel = dedupe, remember_cancel
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fault = req.get("fault", "ok")
                if fault == "lost_request":
                    time.sleep(TIMEOUT * 1.5)
                    return
                if fault == "late":
                    time.sleep(LATE)
                answer = outer.db.tx(lambda c: getattr(outer, req["op"])(c, req))
                if fault == "lost_response":
                    time.sleep(TIMEOUT * 1.5)
                    return
                try:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(json.dumps(answer).encode())
                except OSError:
                    pass  # 보낸 쪽이 이미 기다리기를 그만둠

            def log_message(self, *_):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads, request_queue_size = True, 256

        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def pay(self, c, req):
        if c.execute("SELECT 1 FROM canceled WHERE id=?", (req["id"],)).fetchone():
            return {"result": "이미 취소된 요청"}
        if self.dedupe and c.execute("SELECT 1 FROM done WHERE id=?", (req["id"],)).fetchone():
            return {"result": "ok"}  # 새로 처리하지 않고 처음과 같은 답을 돌려줌
        c.execute("INSERT INTO done(id, amount) VALUES(?,?)", (req["id"], AMOUNT))
        return {"result": "ok"}

    def inquire(self, c, req):
        found = c.execute("SELECT 1 FROM done WHERE id=?", (req["id"],)).fetchone()
        return {"result": "ok" if found else "없음"}

    def cancel(self, c, req):
        c.execute("DELETE FROM done WHERE id=?", (req["id"],))
        if self.remember_cancel:
            c.execute("INSERT OR IGNORE INTO canceled VALUES(?)", (req["id"],))
        return {"result": "ok"}


def call(url, **body):
    """상대 회사에 요청합니다. 1초 안에 답이 없으면 TimeoutError."""
    req = urllib.request.Request(url, json.dumps(body).encode())
    try:
        return json.load(urllib.request.urlopen(req, timeout=TIMEOUT))["result"]
    except OSError as e:
        raise TimeoutError from e


# ---------- 우리 회사: 답이 없을 때 할 일만 바꿔 가며 비교 ----------
def undo_now(url, i):          # 상대에게 묻지 않고 우리 쪽만 되돌림
    return "취소"

def resend_new(url, i):        # 번호를 새로 붙여 다시 보냄
    return "완료" if call(url, op="pay", id=f"{i}-again") == "ok" else "취소"

def ask_once(url, i):          # 한 번 조회하고, 없으면 되돌림
    return "완료" if call(url, op="inquire", id=str(i)) == "ok" else "취소"

def resend_same(url, i):       # 같은 번호로 다시 보냄
    return "완료" if call(url, op="pay", id=str(i)) == "ok" else "취소"

def net_cancel(url, i):        # 상대에게 "그 요청은 없던 일로" 하고 우리 쪽도 되돌림
    call(url, op="cancel", id=str(i))
    return "취소"


def run(on_timeout, dedupe=False, remember_cancel=False):
    with tempfile.TemporaryDirectory() as d:
        partner = Partner(os.path.join(d, "partner.db"), dedupe, remember_cancel)
        ours = DB(os.path.join(d, "ours.db"), "CREATE TABLE job(id TEXT PRIMARY KEY, status TEXT);")

        def one(i):
            # 송금이면 출금, 주문이면 재고 확보에 해당합니다. 외부 호출 전에 커밋합니다.
            ours.tx(lambda c: c.execute("INSERT INTO job VALUES(?, '확인 중')", (str(i),)))
            try:
                status = "완료" if call(partner.url, op="pay", id=str(i), fault=FAULTS[i]) == "ok" else "취소"
            except TimeoutError:
                status = on_timeout(partner.url, i)
            ours.tx(lambda c: c.execute("UPDATE job SET status=? WHERE id=?", (status, str(i))))

        with ThreadPoolExecutor(30) as pool:
            list(pool.map(one, range(N)))
        time.sleep(LATE + 0.5)  # 늦게 도착한 요청까지 모두 처리되기를 기다림

        status = dict(ours.conn.execute("SELECT id, status FROM job"))
        paid = {}
        for (key,) in partner.db.conn.execute("SELECT id FROM done"):
            key = key.split("-")[0]
            paid[key] = paid.get(key, 0) + 1
        partner.server.shutdown()
        out = {"완료": 0, "취소": 0, "취소했는데 상대는 처리": 0, "두 번 처리": 0, "완료인데 상대는 처리 안 함": 0}
        wrong = {}
        for i in range(N):
            s, p = status[str(i)], paid.get(str(i), 0)
            out[s] += 1
            bad = "취소했는데 상대는 처리" if s == "취소" and p else "두 번 처리" if p > 1 else \
                  "완료인데 상대는 처리 안 함" if s == "완료" and not p else None
            if bad:
                out[bad] += 1
                wrong[FAULTS[i]] = wrong.get(FAULTS[i], 0) + 1
        out["어긋난 금액"] = sum(out[k] for k in ("취소했는데 상대는 처리", "두 번 처리", "완료인데 상대는 처리 안 함")) * AMOUNT
        out["어긋난 원인"] = wrong
        return out


CASES = {
    "bank": [("바로 되돌리기", undo_now, {}), ("새 번호로 다시 보내기", resend_new, {}),
             ("한 번 조회하고 정하기", ask_once, {}), ("같은 번호로 다시 보내기", resend_same, {"dedupe": True})],
    "shop": [("주문만 취소하기", undo_now, {}), ("결제 취소 요청 (PG가 기억 안 함)", net_cancel, {}),
             ("결제 취소 요청 (PG가 기억함)", net_cancel, {"remember_cancel": True}),
             ("같은 번호로 다시 결제", resend_same, {"dedupe": True})],
}

if __name__ == "__main__":
    results = Path(__file__).parent / "results"
    results.mkdir(exist_ok=True)
    for name in sys.argv[1:] or CASES:
        rows = {}
        for title, fn, opt in CASES[name]:
            rows[title] = run(fn, **opt)
            print(f"[{name}] {title}: {rows[title]}", flush=True)
        (results / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
