"""주문 서버 한 대. 외부 라이브러리는 pymysql, redis 두 개만 씁니다."""
import hashlib, json, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pymysql, redis

NAME = os.environ["NAME"]
shared = redis.Redis(host="redis", decode_responses=True, socket_timeout=2)
local = threading.local()

carts = {}                       # 장바구니: 이 서버의 메모리에만 있음
stock_lock = threading.Lock()    # 재고 자물쇠: 이 서버 안에서만 통함


def db():
    if not getattr(local, "conn", None):
        local.conn = pymysql.connect(host="db", user="root", password="lab", database="shop",
                                     autocommit=True, connect_timeout=2, read_timeout=10)
    return local.conn


def query(sql, *args):
    with db().cursor() as c:
        n = c.execute(sql, args)
        return c.fetchone() if sql.lstrip().upper().startswith("SELECT") else n


def cpu_work():
    """주문 확인과 금액 계산을 대신하는 계산. CPU를 7ms쯤 씁니다."""
    x = b"order"
    for _ in range(14000):
        x = hashlib.sha256(x).digest()


def order(q):
    """서버의 CPU만 쓰는 주문"""
    cpu_work()


def order_db(q):
    """모두가 같은 재고 한 줄을 고치는 주문. 한 건이 그 줄을 약 20ms 잡고 있습니다."""
    cpu_work()
    db().begin()
    try:
        query("SELECT qty FROM stock WHERE id = 1 FOR UPDATE")
        time.sleep(0.02)
        query("UPDATE stock SET qty = qty - 1 WHERE id = 1")
        db().commit()
    except Exception:
        db().rollback()
        raise


def cart_add(q):
    user, item = q["user"][0], q["item"][0]
    if q["store"][0] == "redis":
        shared.rpush("cart:" + user, item)
    else:
        carts.setdefault(user, []).append(item)


def cart(q):
    user = q["user"][0]
    return shared.lrange("cart:" + user, 0, -1) if q["store"][0] == "redis" else carts.get(user, [])


def buy(q):
    """재고를 확인하고, 결제(20ms)하고, 재고를 줄입니다."""
    if q["how"][0] == "lock":                       # 서버 안의 자물쇠로 막기
        with stock_lock:
            if query("SELECT qty FROM stock WHERE id = 2")[0] <= 0:
                return False
            time.sleep(0.02)
            query("UPDATE stock SET qty = qty - 1 WHERE id = 2")
            return True
    # 확인과 감소를 데이터베이스에 한 문장으로 맡기기
    if query("UPDATE stock SET qty = qty - 1 WHERE id = 2 AND qty > 0") == 0:
        return False
    time.sleep(0.02)
    return True


ROUTES = {"/order": order, "/order-db": order_db, "/cart/add": cart_add, "/cart": cart, "/buy": buy}


class Handler(BaseHTTPRequestHandler):
    def handle_one(self):
        u = urlparse(self.path)
        try:
            code, body = 200, {"server": NAME, "result": ROUTES[u.path](parse_qs(u.query))}
        except Exception as e:
            local.conn = None
            code, body = 500, {"server": NAME, "error": type(e).__name__}
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_one

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


Server(("", 8000), Handler).serve_forever()
