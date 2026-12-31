"""고장 난 네트워크 역할. 결제 요청을 전달하되, 실험에서 지정한 요청만 도중에 사라지게 합니다.
Lose: request 이면 요청을 전달하지 않고, Lose: reply 이면 결제가 끝난 뒤 온 답을 전달하지 않습니다.
어느 쪽이든 오류를 알려 주지 않고 조용히 있습니다."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def silence(self):
        self.connection.settimeout(60)
        try:
            self.connection.recv(1)                  # 손님이 포기하고 연결을 끊을 때까지
        except OSError:
            pass
        self.close_connection = True

    def do_POST(self):
        lose = self.headers.get("Lose")
        if lose == "request":
            return self.silence()
        c = http.client.HTTPConnection("lb", 80, timeout=60)
        c.request("POST", self.path, headers={"Idempotency-Key": self.headers.get("Idempotency-Key", "")})
        r = c.getresponse()
        data = r.read()
        c.close()
        if lose == "reply":
            return self.silence()
        self.send_response(r.status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 512
    daemon_threads = True

    def handle_error(self, *a):
        pass


Server(("", 9000), Handler).serve_forever()
