"""실험에 쓰는 가짜 프로그램들. 실제로 메모리를 잡고 값을 써서 물리 메모리를 차지합니다.

python3 app.py web <포트> <MB>          메모리를 잡아 두고 HTTP 요청에 답함 (쇼핑몰, 관리자)
python3 app.py leak <MB> <초당 MB>      처음 크기에서 계속 늘어남 (프로세스 하나로 도는 배치)
python3 app.py workers <개수> <MB> <초당 MB>  작업 프로세스를 여러 개 띄우고, 각자 조금씩 늘어남
python3 app.py burst <개수> <MB> <MB>   작업 프로세스들이 1초 쉬었다가 두 번째 크기를 한꺼번에 나눠 잡음
"""
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

MB = 1024 * 1024
kept = []


def take(mb):
    # 0이 아닌 값을 써야 운영체제가 실제 메모리를 내줍니다
    kept.append(bytearray(b"\x01") * int(mb * MB))


def leak(start, per_sec):
    take(start)
    while True:
        time.sleep(0.1)
        take(per_sec / 10)


mode, args = sys.argv[1], [float(a) for a in sys.argv[2:]]
try:
    if mode == "web":
        take(args[1])

        class Hello(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *a):
                pass

        HTTPServer(("127.0.0.1", int(args[0])), Hello).serve_forever()
    elif mode == "leak":
        leak(*args)
    elif mode == "workers":
        n = int(args[0])
        for _ in range(n):
            if os.fork() == 0:
                leak(args[1] / n, args[2] / n)
        while True:
            time.sleep(1)
    elif mode == "burst":
        n = int(args[0])
        for _ in range(n):
            if os.fork() == 0:
                take(args[1] / n)
                time.sleep(1)
                take(args[2] / n)
                time.sleep(60)
        while True:
            time.sleep(1)
except MemoryError:
    print(f"MemoryError pid={os.getpid()}", flush=True)
    os._exit(12)
