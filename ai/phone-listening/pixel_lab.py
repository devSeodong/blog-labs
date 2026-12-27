"""추적 픽셀 실험: 서로 다른 사이트 두 곳에 같은 광고 서버의 1픽셀 그림을 넣고, 광고 서버에 무엇이 남는지 봅니다.

모두 내 컴퓨터 안에서만 돕니다. camera-shop.test, travel-blog.test, ads.test는 이 실험용 가짜 주소입니다.
"""
import json, os, ssl, subprocess, tempfile, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import sync_playwright

PORT, LOG = 8443, []
PAGES = {
    "camera-shop.test": '<h1>필름카메라</h1><img src="https://ads.test:8443/p.gif?event=view_item&item=film_camera">',
    "travel-blog.test": '<h1>제주 여행기</h1><img src="https://ads.test:8443/p.gif?event=page_view">',
}
GIF = bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers["Host"].split(":")[0]
        self.send_response(200)
        if host == "ads.test" and self.path.startswith("/p.gif"):
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            sent = self.headers.get("Cookie", "")
            uid = sent.split("uid=")[1][:8] if "uid=" in sent else uuid.uuid4().hex[:8]
            LOG.append({"uid": uid, "쿠키를 갖고 왔나": bool(sent), "보던 사이트": self.headers.get("Referer", "-"), **q})
            self.send_header("Set-Cookie", f"uid={uid}; SameSite=None; Secure; Max-Age=86400")
            self.send_header("Content-Type", "image/gif"); self.end_headers(); self.wfile.write(GIF)
        else:
            self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(PAGES.get(host, "").encode())
    def log_message(self, *a): pass

def visit(p, block):
    LOG.clear()
    prof = Path(tempfile.mkdtemp()); (prof / "Default").mkdir()
    # 크로미움 설정의 '제3자 쿠키 차단'과 같은 값입니다 (0 허용, 1 차단)
    (prof / "Default/Preferences").write_text(json.dumps({"profile": {"cookie_controls_mode": int(block)}}))
    ctx = p.chromium.launch_persistent_context(prof, ignore_https_errors=True, executable_path=os.environ.get("CHROME"),
        args=["--host-resolver-rules=MAP *.test 127.0.0.1", "--no-proxy-server"])
    page = ctx.new_page()
    for site in PAGES:
        page.goto(f"https://{site}:{PORT}/", wait_until="networkidle")
    ctx.close()
    return list(LOG)

tmp = Path(tempfile.mkdtemp())
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=ads.test",
                "-keyout", tmp / "k.pem", "-out", tmp / "c.pem"], check=True, capture_output=True)
srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(tmp / "c.pem", tmp / "k.pem")
srv.socket = tls.wrap_socket(srv.socket, server_side=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    for title, block in [("제3자 쿠키 허용", False), ("제3자 쿠키 차단", True)]:
        print(f"[{title}] 광고 서버에 남은 기록")
        for r in visit(p, block):
            print(" ", json.dumps(r, ensure_ascii=False))
