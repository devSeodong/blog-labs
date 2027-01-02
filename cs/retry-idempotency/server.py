"""결제 서버. 충전해 둔 잔액에서 돈을 빼는 결제라서, 결제 기록이 우리 데이터베이스에 남습니다."""
import http.client, json, os, queue, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pymysql

local = threading.local()
pool = queue.LifoQueue()                             # 데이터베이스 연결을 돌려쓰는 곳


def db():
    if not getattr(local, "conn", None):
        try:
            local.conn = pool.get_nowait()
        except queue.Empty:
            local.conn = connect()
    return local.conn


def connect():
    return pymysql.connect(host="db", user="root", password="lab", database="pay",
                           autocommit=True, connect_timeout=5, read_timeout=30)


def query(sql, *args):
    with db().cursor() as c:
        n = c.execute(sql, args)
        return c.fetchone() if sql.lstrip().upper().startswith("SELECT") else n


class Reply(Exception):
    def __init__(self, code, body):
        self.code, self.body = code, body


def charge(r):
    query("INSERT INTO payments (order_id, amount) VALUES (%s, %s)", r["order"], int(r["amount"]))
    return json.dumps({"order": r["order"], "paid": int(r["amount"])})


def work(r, part="ms"):
    time.sleep(float(r.get(part, 0)) / 1000)


def crash(r):
    if r.get("crash"):
        os._exit(1)                                  # 처리 도중에 서버가 죽는 상황


def same_body(r, saved):
    if saved != r["body"]:
        raise Reply(422, {"error": "같은 키로 다른 내용을 보냈습니다"})


# ---- 결제 방법 여섯 가지

def none(r):
    """키를 보지 않습니다."""
    work(r)
    a = charge(r)
    work(r, "after")                                 # 결제한 뒤에 남은 일 (영수증 보내기 등)
    return a


def check(r):
    """키가 있는지 먼저 조회하고, 없으면 결제한 뒤에 키를 저장합니다."""
    row = query("SELECT answer FROM idem_naive WHERE k = %s", r["key"])
    if row:
        return row[0]
    work(r)
    a = charge(r)
    query("INSERT INTO idem_naive VALUES (%s, %s)", r["key"], a)
    return a


def pay_first(r):
    """결제를 저장하고, 따로 키를 저장합니다."""
    row = query("SELECT answer FROM idem WHERE k = %s", r["key"])
    if row:
        return row[0]
    a = charge(r)
    crash(r)
    query("INSERT INTO idem (k, body, state, answer) VALUES (%s, %s, 'done', %s)", r["key"], r["body"], a)
    return a


def key_first(r, lease=None):
    """키를 '처리 중'으로 저장하고, 결제가 끝나면 '완료'로 바꿉니다."""
    me = uuid.uuid4().hex
    try:
        query("INSERT INTO idem (k, body, owner, state) VALUES (%s, %s, %s, 'processing')", r["key"], r["body"], me)
    except pymysql.err.IntegrityError:
        body, state, answer = query("SELECT body, state, answer FROM idem WHERE k = %s", r["key"])
        same_body(r, body)
        if state == "done":
            return answer
        # 유효 시간이 지난 '처리 중'만 한 요청이 넘겨받습니다
        if not lease or not query("UPDATE idem SET owner = %s, at = NOW(6) WHERE k = %s AND state = 'processing' "
                                  "AND at < NOW(6) - INTERVAL %s SECOND", me, r["key"], lease):
            raise Reply(409, {"error": "처리 중입니다. 잠시 뒤에 다시 요청하십시오"})
    crash(r)
    work(r)
    db().begin()
    a = charge(r)
    if not query("UPDATE idem SET state = 'done', answer = %s WHERE k = %s AND owner = %s AND state = 'processing'",
                 a, r["key"], me):
        db().rollback()                              # 그사이 다른 요청이 넘겨받았으면 결제를 취소
        raise Reply(409, {"error": "다른 요청이 처리하고 있습니다"})
    db().commit()
    return a


def lease(r):
    """key_first와 같지만 '처리 중'이 3초 넘게 그대로면 다음 요청이 넘겨받습니다."""
    return key_first(r, 3)


def tx(r):
    """키와 결제를 한 트랜잭션에 저장합니다."""
    db().begin()
    try:
        query("INSERT INTO idem (k, body, state) VALUES (%s, %s, 'done')", r["key"], r["body"])
    except pymysql.err.IntegrityError:               # 이미 있는 키: 저장해 둔 답을 돌려줌
        db().rollback()
        body, answer = query("SELECT body, answer FROM idem WHERE k = %s", r["key"])
        same_body(r, body)
        return answer
    work(r)
    a = charge(r)
    crash(r)
    query("UPDATE idem SET answer = %s WHERE k = %s", a, r["key"])
    db().commit()
    return a


HOW = {f.__name__: f for f in (none, check, pay_first, key_first, lease, tx)}

# ---- 재시도 폭주 실험

seats = threading.Semaphore(10)                      # 동시에 10건까지만 처리
calls = 0
count_lock = threading.Lock()


def busy(r):
    """한 건에 50ms. 자리가 없으면 바로 503으로 거절합니다."""
    if not seats.acquire(blocking=False):
        raise Reply(503, {"error": "자리가 없습니다"})
    try:
        work(r)
    finally:
        seats.release()
    return json.dumps({"ok": True})


def layer(r):
    """다음 서버를 부르고, 실패하면 세 번까지 시도합니다. 마지막 서버는 항상 실패합니다."""
    global calls
    n = int(r["n"])
    with count_lock:
        calls += 1
    if n < 3:
        for _ in range(int(r["tries"])):
            c = http.client.HTTPConnection(f"pay{n + 1}", 8000, timeout=10)
            c.request("POST", f"/layer?n={n + 1}&tries={r['tries']}")
            if c.getresponse().status == 200:
                return json.dumps({"ok": True})
    raise Reply(503, {"error": "실패"})


def count(r):
    global calls
    n, calls = calls, 0
    return json.dumps({"calls": n})


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        u = urlparse(self.path)
        r = {k: v[0] for k, v in parse_qs(u.query).items()}
        r["key"] = self.headers.get("Idempotency-Key", "")
        r["body"] = f"{r.get('order')}:{r.get('amount')}"
        try:
            f = HOW[r["how"]] if u.path == "/pay" else {"/busy": busy, "/layer": layer, "/count": count}[u.path]
            code, data = 200, f(r)
        except Reply as e:
            code, data = e.code, json.dumps(e.body, ensure_ascii=False)
        except Exception as e:
            local.conn = None
            code, data = 500, json.dumps({"error": f"{type(e).__name__} {e}"})
        if getattr(local, "conn", None):
            pool.put(local.conn)
            local.conn = None
        data = (data or "").encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 512
    daemon_threads = True

    def handle_error(self, *a):                      # 손님이 먼저 연결을 끊은 경우
        pass


if __name__ == "__main__":
    for _ in range(20):                              # 연결을 미리 만들어 둠
        pool.put(connect())
    Server(("", 8000), Handler).serve_forever()
