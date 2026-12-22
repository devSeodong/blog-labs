"""같은 예약을 세 가지 방법으로 처리하고, 화면이 바뀌었을 때 무엇이 깨지는지 봅니다.

방법 1  API      : 정해진 주소로 예약 요청을 보냅니다. 화면을 쓰지 않습니다.
방법 2  좌표     : 원래 화면에서 기억해 둔 위치를 그대로 클릭합니다.
방법 3  다시 보기: 누를 때마다 화면에서 '예약 확정' 버튼을 찾아 클릭합니다.

실행: pip install playwright && playwright install chromium && python api_vs_gui.py
"""
import json
import statistics
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

RUNS = 20
SCREENS = ["원래 화면", "위에 공지 배너", "두 버튼 자리 바뀜", "버튼이 1초 늦게 뜸"]
state = {"result": "아무 일 없음"}


def page_html(screen):
    ok = '<button onclick="send(\'예약됨\')">예약 확정</button>'
    no = '<button onclick="send(\'취소됨\')">예약 취소</button>'
    buttons = no + ok if screen == 2 else ok + no
    banner = '<div style="height:120px;background:#fff4e5">연말 휴무 안내</div>' if screen == 1 else ""
    late = "document.querySelector('#b').style.visibility='hidden';setTimeout(()=>document.querySelector('#b').style.visibility='visible',1000);" if screen == 3 else ""
    return f"""<!doctype html><meta charset="utf-8"><style>body{{margin:0;font-family:sans-serif}}
h1{{margin:20px}}button{{width:160px;height:56px;margin:20px;font-size:18px}}</style>
{banner}<h1>12월 24일 오후 3시</h1><div id="b">{buttons}</div>
<script>function send(r){{fetch('/click',{{method:'POST',body:r}})}}{late}</script>"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="text/html; charset=utf-8"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        self.reply(page_html(int(self.path.strip("/") or 0)) if self.path != "/favicon.ico" else "")

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        state["result"] = "예약됨" if self.path == "/api/reservations" else body
        self.reply(json.dumps({"status": state["result"]}, ensure_ascii=False), "application/json")

    def log_message(self, *args):
        pass


def wait_result(timeout=0.3):
    end = time.perf_counter() + timeout
    while state["result"] == "아무 일 없음" and time.perf_counter() < end:
        time.sleep(0.002)
    return state["result"]


def by_api(base, page, screen, spot):
    data = json.dumps({"date": "2026-12-24", "time": "15:00"}).encode()
    urllib.request.urlopen(urllib.request.Request(base + "/api/reservations", data)).read()


def by_spot(base, page, screen, spot):
    page.goto(f"{base}/{screen}")
    page.mouse.click(*spot)


def by_look(base, page, screen, spot):
    page.goto(f"{base}/{screen}")
    page.get_by_role("button", name="예약 확정").click()


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 600})
        page.goto(base + "/0")
        box = page.get_by_role("button", name="예약 확정").bounding_box()
        spot = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        for name, act in (("API", by_api), ("좌표", by_spot), ("다시 보기", by_look)):
            for screen, label in enumerate(SCREENS):
                results, times = [], []
                for _ in range(RUNS):
                    state["result"] = "아무 일 없음"
                    start = time.perf_counter()
                    act(base, page, screen, spot)
                    results.append(wait_result())
                    times.append((time.perf_counter() - start) * 1000)
                count = {r: results.count(r) for r in sorted(set(results))}
                rows.append({"방법": name, "화면": label, "결과": count, "중앙값_ms": round(statistics.median(times), 1)})
                print(f"{name:6} | {label:12} | {count} | {rows[-1]['중앙값_ms']}ms")
        browser.close()
    out = {"반복": RUNS, "기억한_좌표": spot, "행": rows}
    Path(__file__).with_name("results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
