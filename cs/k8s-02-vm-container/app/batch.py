"""배치 역할을 하는 작은 웹 서버입니다. 자기 자리에서 보이는 것을 알려 줍니다. 표준 라이브러리만 씁니다."""
import http.server
import json
import os
import platform


def seen():
    mem = int(open("/proc/meminfo").readline().split()[1]) // 1024
    return {
        "name": "배치",
        "python": platform.python_version(),
        "kernel": platform.release(),
        "hostname": platform.node(),
        "processes": sum(d.isdigit() for d in os.listdir("/proc")),
        "mem_total_mb": mem,
    }


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps(seen(), ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    http.server.HTTPServer(("", int(os.environ.get("PORT", 8080))), Handler).serve_forever()
