"""예약 하나를 처음부터 끝까지 처리하는 과정을 터미널에 보여 주고, 화면을 frames/에 저장합니다. (모델을 그 자리에서 실행)
실행: python show.py [날짜] [시] [인원] [안내창]   예) python show.py 30 15 2 안내창"""
import json
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import click_test as ct
import pages

args = sys.argv[1:]
day, hour, people = (int(x) for x in (args[:3] if len(args) >= 3 else (30, 15, 2)))
popup = "안내창" in args
F = Path("frames_popup" if popup else "frames")
F.mkdir(exist_ok=True)
CURSOR = """([x, y]) => { let c = document.getElementById('cur'); if (!c) { c = document.createElement('div'); c.id = 'cur'; c.style.cssText = 'position:fixed;z-index:99;pointer-events:none;width:0;height:0';
 c.innerHTML = '<svg width="34" height="44" viewBox="0 0 17 22"><path d="M1 1v17l4.5-4 2.8 6.5 3-1.3-2.8-6.3H15z" fill="#111" stroke="#fff" stroke-width="1.3"/></svg>'; document.body.append(c) } c.style.left = x + 'px'; c.style.top = y + 'px' }"""
task = f"식당을 12월 {day}일 {hour}:00, {people}명으로 예약하기 (인원은 1명에서 시작)"
print(f"모델   {ct.MODEL}\n할 일  {task}\n")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
    page = browser.new_page(viewport={"width": pages.W, "height": pages.H})
    page.set_content(pages.booking_page(popup))
    at, log, n, begin, rec = (1150, 700), [], 0, time.time(), []
    def snap():
        global n
        page.screenshot(path=F / f"{n:03d}.png")
        n += 1
    for i in range(1, 13):
        im = ct.shot(page)                                     # 1. 화면을 찍습니다 (표시용 커서는 넣지 않음)
        page.evaluate(CURSOR, at); snap()
        ans, sec = ct.ask(ct.STEP.format(task=task, log=", ".join(log) or "없음"), im, 100)   # 2. 모델에게 묻습니다
        label = (re.search(r'"label"\s*:\s*"([^"]*)"', ans) or [0, "?"])[1]
        spot = ct.to_screen(ans)
        rec.append({"label": label, "answer": ans, "point": spot, "sec": sec, "frame": n - 1})
        if label == "끝" or not spot:
            print(f"{i:2d}  {sec:4.1f}초  {label}")
            break
        raw = re.search(r"\[[^\]]*\]", ans)[0]
        print(f"{i:2d}  {sec:4.1f}초  {label:<8}  모델의 답 {raw:<11} → 화면 픽셀 ({spot[0]:.0f}, {spot[1]:.0f}) 클릭", flush=True)
        for k in range(1, 7):
            e = 1 - (1 - k / 6) ** 3
            page.evaluate(CURSOR, [at[0] + (spot[0] - at[0]) * e, at[1] + (spot[1] - at[1]) * e]); snap()
        at = spot
        page.evaluate("() => document.getElementById('cur').remove()")
        page.mouse.click(*spot)                                # 3. 누릅니다
        page.wait_for_timeout(150)
        log.append(label)
    s = page.evaluate("S")
    ok = s["done"] and (s["day"], s["time"], s["n"]) == (day, hour, people)
    print(f"\n결과   {'성공' if ok else '실패'} (화면 상태: 12월 {s['day']}일 {s['time']}시 {s['n']}명, 예약 {'완료' if s['done'] else '안 됨'}) · 전체 {time.time() - begin:.0f}초")
    json.dump({"task": [day, hour, people], "popup": popup, "ok": ok, "steps": rec}, open(F / "steps.json", "w"), ensure_ascii=False, indent=1)
    browser.close()
