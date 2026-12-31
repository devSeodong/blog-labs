"""주문을 받는 작은 웹 서버입니다. 고장을 일부러 낼 수 있습니다. 표준 라이브러리만 씁니다.

GET /       주문 받기 (어느 컨테이너의 어떤 버전이 받았는지 응답)
GET /crash  프로세스가 비정상 종료
GET /hang   프로세스는 살아 있지만 더는 응답하지 않음 (교착 상태 흉내)

VERSION 버전 이름, WARMUP 켜진 뒤 주문을 받기까지 걸리는 초, BROKEN=1 이면 모든 주문에 500을 응답
"""
import http.server
import os
import platform
import threading
import time

VERSION = os.environ.get("VERSION", "v1")
BROKEN = os.environ.get("BROKEN") == "1"
stuck = threading.Event()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/crash":
            os._exit(1)
        if self.path == "/hang":
            stuck.set()
        while stuck.is_set():
            time.sleep(1)
        body = f"{VERSION} {platform.node()}\n".encode()
        self.send_response(500 if BROKEN else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    time.sleep(float(os.environ.get("WARMUP", "0")))
    server = http.server.ThreadingHTTPServer(("", 8080), Handler)
    server.serve_forever()
