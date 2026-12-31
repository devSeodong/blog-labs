"""학습용 가상 은행. 역할마다 프로세스와 데이터베이스가 따로 있습니다.

python bank.py core      계정계: 잔액과 원장을 바꾸는 유일한 곳
python bank.py channel   채널계: 앱의 요청을 받고, 조회용 사본을 가짐
python bank.py info      정보계: 원장을 모아 통계를 냄
"""
import json, sys, threading, time
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import psycopg

DB = {"core": 55431, "channel": 55432, "info": 55433}
PORT = {"core": 8101, "channel": 8102, "info": 8103}
COPY_EVERY = {"channel": 0.2, "info": 5.0}   # 계정계에서 새 원장을 가져오는 간격(초)
CASH = 0                                     # ATM 현금 계좌
_local = threading.local()


def db(role):
    """스레드마다 연결 하나를 계속 씁니다."""
    c = getattr(_local, "conn", None)
    if c is None or c.closed:
        c = _local.conn = psycopg.connect(
            f"host=127.0.0.1 port={DB[role]} dbname=bank user=postgres password=lab", autocommit=True)
    return c


def call(role, method, path, body=None, timeout=10):
    """다른 시스템을 HTTP로 호출합니다."""
    h = getattr(_local, "http", None) or {}
    _local.http = h
    if role not in h:
        h[role] = HTTPConnection("127.0.0.1", PORT[role], timeout=timeout)
    try:
        h[role].request(method, path, json.dumps(body) if body is not None else None)
        r = h[role].getresponse()
        return r.status, json.loads(r.read())
    except Exception:
        h.pop(role).close()
        raise


# ---------------------------------------------------------------- 계정계
def core_transfer(tx_no, src, dst, amount):
    c = db("core")
    with c.transaction():
        # 번호가 작은 계좌부터 잠가서 서로 기다리는 일(교착)을 막음
        rows = dict(c.execute("SELECT no, balance FROM account WHERE no = ANY(%s) ORDER BY no FOR UPDATE",
                              ([src, dst],)).fetchall())
        if rows[src] < amount:
            return 409, {"error": "잔액 부족"}
        for no, change in ((src, -amount), (dst, amount)):
            c.execute("UPDATE account SET balance = balance + %s WHERE no = %s", (change, no))
            c.execute("INSERT INTO ledger (tx_no, account_no, amount, balance_after) VALUES (%s, %s, %s, %s)",
                      (tx_no, no, change, rows[no] + change))
    return 200, {"tx_no": tx_no, "balance": rows[src] - amount, "committed": time.time()}


def core_events(xid, id_):
    """마지막으로 가져간 곳 다음의 원장. 아직 끝나지 않은 트랜잭션보다 뒤에 있는 줄은 내주지 않음."""
    rows = db("core").execute(
        """SELECT xid::text, id, tx_no, account_no, amount, balance_after, extract(epoch FROM at)::float8
           FROM ledger WHERE (xid, id) > (%s::xid8, %s) AND xid < pg_snapshot_xmin(pg_current_snapshot())
           ORDER BY ledger.xid, id LIMIT 5000""", (xid, id_)).fetchall()
    return 200, rows


# ---------------------------------------------------------------- 채널계·정보계의 사본
def copy_loop(role):
    while True:
        try:
            c = db(role)
            while True:
                xid, id_ = c.execute("SELECT xid::text, id FROM copied").fetchone()
                st, rows = call("core", "GET", f"/events?xid={xid}&id={id_}")
                if st != 200 or not rows:
                    break
                with c.transaction():
                    with c.cursor() as cur:
                        cur.executemany(
                            """INSERT INTO ledger (id, tx_no, account_no, amount, balance_after, at)
                               VALUES (%s, %s, %s, %s, %s, to_timestamp(%s))""", [r[1:] for r in rows])
                        if role == "channel":
                            cur.executemany("UPDATE account SET balance = %s WHERE no = %s", [(r[5], r[3]) for r in rows])
                    c.execute("UPDATE copied SET xid = %s::xid8, id = %s, at = now()", (rows[-1][0], rows[-1][1]))
        except (OSError, HTTPException):
            pass          # 계정계가 꺼져 있으면 다음 차례에 다시 시도
        time.sleep(COPY_EVERY[role])


def view(role, no):
    c = db(role)
    bal = c.execute("SELECT balance FROM account WHERE no = %s", (no,)).fetchone()[0]
    hist = c.execute("SELECT tx_no, amount, balance_after FROM ledger WHERE account_no = %s ORDER BY id DESC LIMIT 5",
                     (no,)).fetchall()
    return 200, {"balance": bal, "history": hist}


STATS = """SELECT account_no %% 100 AS branch, date_trunc('day', at) AS day, count(*), sum(abs(amount)), avg(balance_after)
           FROM ledger GROUP BY 1, 2 ORDER BY 4 DESC LIMIT %s"""


def route(role, method, path, q, body):
    if role in ("core", "info") and path == "/stats":
        return 200, [[r[0], r[2], int(r[3])] for r in db(role).execute(STATS, (5,)).fetchall()]
    if role == "core":
        if path == "/transfer":
            return core_transfer(body["tx_no"], body["src"], body["dst"], body["amount"])
        if path == "/events":
            return core_events(q["xid"], int(q["id"]))
        if path == "/account":
            return view("core", int(q["no"]))
    if role == "channel":
        if path == "/transfer":                       # 앱의 송금: 검사하고 계정계에 부탁
            if body["amount"] <= 0:
                return 400, {"error": "금액 오류"}
            return call("core", "POST", "/transfer", body)
        if path == "/account":                        # 앱의 조회: 사본 또는 계정계
            return view("channel", int(q["no"])) if q.get("from") == "copy" else call("core", "GET", f"/account?no={q['no']}")
    return 404, {}


def serve(role):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def do(self):
            u = urlparse(self.path)
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n)) if n else None
            try:
                st, out = route(role, self.command, u.path, {k: v[0] for k, v in parse_qs(u.query).items()}, body)
            except Exception as e:
                st, out = 503, {"error": type(e).__name__}
            b = json.dumps(out).encode()
            self.send_response(st)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        do_GET = do_POST = do

        def log_message(self, *a):
            pass

    if role != "core":
        threading.Thread(target=copy_loop, args=(role,), daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT[role]), H)
    srv.daemon_threads = True
    srv.serve_forever()


if __name__ == "__main__":
    serve(sys.argv[1])
