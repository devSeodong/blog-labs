"""AI Agent 뚜껑 열기 2편 실험: 화면 그림만 보고 어디를 눌러야 할지 맞히기

준비: ollama pull qwen3-vl:4b-instruct
      pip install playwright pillow && playwright install chromium
실행: python click_test.py            → results.json, shots/ (중간에 끊겨도 이어서 실행)

A  버튼 크기와 그림 크기를 바꿔 가며 좌표 묻기
B  네 가지 부탁 × 세 가지 방법(좌표, 번호표, 화면 구조 글)
C  스크린샷 → 판단 → 클릭을 되풀이해 식당 예약 끝내기
D  화면을 찍은 뒤 누르기 전에 화면이 바뀌면
"""
import base64
import io
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

import pages

MODEL = os.environ.get("MODEL", "qwen3-vl:4b-instruct")
URL = "http://localhost:11434/api/chat"
OUT, SHOTS = Path("results.json"), Path("shots")
SHOTS.mkdir(exist_ok=True)
R = json.loads(OUT.read_text()) if OUT.exists() else {"model": MODEL}


def ask(text, image=None, n=80):
    msg = {"role": "user", "content": text}
    if image is not None:
        buf = io.BytesIO()
        image.save(buf, "PNG")
        msg["images"] = [base64.b64encode(buf.getvalue()).decode()]
    body = {"model": MODEL, "messages": [msg], "stream": False,
            "options": {"temperature": 0, "seed": 7, "num_predict": n, "num_ctx": 8192}}
    t = time.time()
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    ans = json.load(urllib.request.urlopen(req, timeout=600))["message"]["content"].strip()
    return ans, round(time.time() - t, 2)


def shot(page):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def to_screen(ans):
    """Qwen3-VL은 그림의 가로와 세로를 각각 0~1000으로 본 좌표를 답합니다. 실제 화면의 픽셀로 바꿉니다."""
    m = re.search(r"\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)", ans)
    return (float(m[1]) * pages.W / 1000, float(m[2]) * pages.H / 1000) if m else None


POINT = '화면에서 {t}을 찾아, 눌러야 할 한가운데 위치를 JSON으로만 답하세요. 형식: {{"point_2d": [x, y]}}'


def goal_box(page):
    return page.evaluate("(() => { const r = document.querySelector('[data-goal]').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom] })()")


def inside(p, b):
    return bool(p and b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3])


def save(key, rows):
    R[key] = rows
    OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1))


def run_a(page):
    rows = R.get("A", [])
    seen = {(r["size"], r["seed"], r["width"]) for r in rows}
    for size in range(len(pages.SIZES)):
        for seed in range(12):
            html, target = pages.size_page(size, seed)
            page.set_content(html)
            im, box = shot(page), goal_box(page)
            if seed == 0:
                im.save(SHOTS / f"A_{size}.png")
            for width in (1280, 640, 320):
                if (size, seed, width) in seen:
                    continue
                small = im if width == 1280 else im.resize((width, width * pages.H // pages.W), Image.LANCZOS)
                ans, sec = ask(POINT.format(t=target), small)
                p = to_screen(ans)
                off = None if not p else round(((p[0] - (box[0] + box[2]) / 2) ** 2 + (p[1] - (box[1] + box[3]) / 2) ** 2) ** .5, 1)
                rows.append({"size": size, "seed": seed, "width": width, "hit": inside(p, box), "off": off, "point": p, "box": box, "answer": ans, "sec": sec})
                save("A", rows)
        done = [r for r in rows if r["size"] == size]
        print("A", pages.SIZES[size][:2], {w: sum(r["hit"] for r in done if r["width"] == w) for w in (1280, 640, 320)}, flush=True)


def run_b(first):
    context = first.context.browser.new_context(viewport={"width": pages.W, "height": pages.H})
    rows = R.get("B", [])
    seen = {(r["kind"], r["seed"], r["how"]) for r in rows}
    for kind in pages.KINDS:
        for seed in range(15):
            page = context.new_page()  # 새 탭에서 열어 요소 번호(ref)가 매번 1부터 시작하게 합니다
            html, target = pages.admin_page(seed, kind)
            page.set_content(html)
            box = goal_box(page)
            plain = shot(page)
            tree = page.locator("body").aria_snapshot(mode="ai")
            goal_ref = next((m for m in re.findall(r"\[ref=(\w+)\]", tree) if page.locator(f"aria-ref={m}").evaluate("e => e.hasAttribute('data-goal')")), None)
            number = page.evaluate(pages.MARK)
            marked = shot(page)
            if seed == 0:
                plain.save(SHOTS / f"B_{kind}.png"), marked.save(SHOTS / f"B_{kind}_번호표.png")
                (SHOTS / f"B_{kind}_구조.txt").write_text(tree)
            for how in ("좌표", "번호표", "화면 구조"):
                if (kind, seed, how) in seen:
                    continue
                if how == "좌표":
                    ans, sec = ask(POINT.format(t=target), plain)
                    hit = inside(to_screen(ans), box)
                elif how == "번호표":
                    ans, sec = ask(f'버튼마다 왼쪽 위에 빨간 번호표가 붙어 있습니다. {target}의 번호를 JSON으로만 답하세요. 형식: {{"number": n}}', marked)
                    m = re.search(r"\d+", ans)
                    hit = bool(m and int(m[0]) == number)
                else:
                    ans, sec = ask(f'다음은 화면에 있는 요소를 글로 적은 목록입니다.\n\n{tree}\n\n{target}의 ref를 JSON으로만 답하세요. 형식: {{"ref": "e1"}}')
                    m = re.search(r"\be\d+\b", ans)
                    hit = bool(m and m[0] == goal_ref)
                rows.append({"kind": kind, "seed": seed, "how": how, "hit": hit, "answer": ans, "goal": {"box": box, "number": number, "ref": goal_ref}, "sec": sec})
                save("B", rows)
            page.close()
        done = [r for r in rows if r["kind"] == kind]
        print("B", kind, {h: sum(r["hit"] for r in done if r["how"] == h) for h in ("좌표", "번호표", "화면 구조")}, flush=True)


STEP = """당신은 화면을 보고 마우스로 일을 처리합니다. 한 번에 한 곳만 누를 수 있습니다.
할 일: {task}
지금까지 누른 것: {log}
지금 화면을 보고, 아직 되지 않은 일 가운데 다음에 누를 곳 하나를 JSON으로만 답하세요.
형식: {{"label": "누를 버튼의 글자", "point_2d": [x, y]}}
예약이 완료되었다는 화면이 보이면 {{"label": "끝"}}만 답하세요."""
JOBS = [(30, 15, 2), (27, 18, 3), (31, 12, 4), (28, 19, 2), (26, 14, 3), (29, 17, 1), (30, 13, 2), (31, 16, 3), (27, 12, 1), (28, 18, 4)]


def run_c(first):
    context = first.context.browser.new_context(viewport={"width": pages.W, "height": pages.H})
    rows = R.get("C", [])
    seen = {(r["job"], r["popup"]) for r in rows}
    for popup in (False, True):
        for j, (day, hour, people) in enumerate(JOBS):
            if (j, popup) in seen:
                continue
            page = context.new_page()  # 같은 탭에 다시 넣으면 화면 안의 스크립트 변수가 겹칩니다
            page.set_content(pages.booking_page(popup))
            task, log, steps = f"식당을 12월 {day}일 {hour}:00, {people}명으로 예약하기 (인원은 1명에서 시작)", [], []
            for i in range(12):
                im = shot(page)
                if j == 0:
                    im.save(SHOTS / f"C_{'popup' if popup else 'plain'}_{i}.png")
                ans, sec = ask(STEP.format(task=task, log=", ".join(log) or "없음"), im, 100)
                label = (re.search(r'"label"\s*:\s*"([^"]*)"', ans) or [0, "?"])[1]
                p = to_screen(ans)
                steps.append({"label": label, "point": p, "answer": ans, "sec": sec})
                if label == "끝" or not p:
                    break
                page.mouse.click(*p)
                log.append(label)
                page.wait_for_timeout(150)
            s = page.evaluate("S")
            good = s["done"] and (s["day"], s["time"], s["n"]) == (day, hour, people)
            rows.append({"job": j, "popup": popup, "task": [day, hour, people], "ok": good, "state": s, "steps": steps})
            save("C", rows)
            page.close()
            print("C", "안내 창" if popup else "기본", (day, hour, people), "성공" if good else "실패", s, [x["label"] for x in steps], flush=True)


def run_d(page):
    """화면을 찍고 모델이 답하는 사이에 높이 120px짜리 공지가 위에 끼어들어 버튼이 아래로 밀립니다."""
    rows = R.get("D", [])
    seen = {(r["seed"], r["when"]) for r in rows}
    push = "() => { const d = document.createElement('div'); d.style.cssText = 'height:120px;background:#fff4e5;padding:40px 32px;font-size:22px'; d.textContent = '연말 휴무 안내'; document.body.prepend(d) }"
    for seed in range(15):
        for when in ("찍기 전", "찍은 뒤", "찍은 뒤, 누르기 전에 다시 확인"):
            if (seed, when) in seen:
                continue
            html, target = pages.admin_page(seed, "같은 버튼 여러 개")
            page.set_content(html)
            page.evaluate("() => { window.hit = null; document.addEventListener('click', e => window.hit = e.target.closest('button') ? (e.target.closest('[data-goal]') ? '맞는 버튼' : '다른 버튼') : '빈 곳') }")
            if when == "찍기 전":
                page.evaluate(push)
            im = shot(page)
            ans, sec = ask(POINT.format(t=target), im)
            if when != "찍기 전":
                page.evaluate(push)
            again = False
            if "다시" in when and shot(page).tobytes() != im.tobytes():
                ans, more = ask(POINT.format(t=target), shot(page))
                again, sec = True, round(sec + more, 2)
            p = to_screen(ans)
            if p:
                page.mouse.click(*p)
            rows.append({"seed": seed, "when": when, "result": page.evaluate("window.hit"), "again": again, "point": p, "sec": sec})
            save("D", rows)
    for when in ("찍기 전", "찍은 뒤", "찍은 뒤, 누르기 전에 다시 확인"):
        got = [r["result"] for r in rows if r["when"] == when]
        print("D", when, {k: got.count(k) for k in ("맞는 버튼", "다른 버튼", "빈 곳")}, flush=True)


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        page = browser.new_page(viewport={"width": pages.W, "height": pages.H})
        for name in (sys.argv[1:] or ["A", "B", "C", "D"]):
            {"A": run_a, "B": run_b, "C": run_c, "D": run_d}[name](page)
        browser.close()
