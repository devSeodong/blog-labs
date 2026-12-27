"""누른 뒤마다 화면을 따로 읽게 하고, 읽은 값을 다음 질문에 적어 줍니다. followup.py의 F와 같은 예약 10개를 씁니다.
실행: python verify.py → verify.json

F의 '먼저 읽기'는 읽기와 좌표 답하기를 한 번에 시켰더니 좌표를 빼먹었습니다. 여기서는 질문을 둘로 나눕니다.
"""
import json
import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

import click_test as ct
import pages
from followup import JOBS

OUT = Path("verify.json")
rows = json.loads(OUT.read_text()) if OUT.exists() else []
LOOK = '예약 화면입니다. 파란색으로 칠해진 날짜와 시간이 선택된 것이고, 인원은 -와 + 사이의 숫자입니다. JSON으로만 답하세요. 선택되지 않은 것은 null로 적으세요. 형식: {"day": 숫자, "time": "시:분", "people": 숫자}'
STEP = ct.STEP.replace("지금까지 누른 것: {log}", "지금까지 누른 것: {log}\n방금 화면에서 읽은 값: {seen}")

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
    context = browser.new_context(viewport={"width": pages.W, "height": pages.H})
    for j, (day, hour, people) in enumerate(JOBS):
        if any(r["job"] == j for r in rows):
            continue
        page = context.new_page()
        page.set_content(pages.booking_page(False))
        task, log, steps = f"식당을 12월 {day}일 {hour}:00, {people}명으로 예약하기 (인원은 1명에서 시작)", [], []
        for _ in range(14):
            im, real = ct.shot(page), page.evaluate("S")
            look, s1 = ct.ask(LOOK, im) if not real["done"] else ("예약 완료 화면", 0)
            m = re.search(r'"people"\s*:\s*(\d+)', look)
            ans, s2 = ct.ask(STEP.format(task=task, log=", ".join(log) or "없음", seen=look), im, 100)
            label = (re.search(r'"label"\s*:\s*"([^"]*)"', ans) or [0, "?"])[1]
            m2 = re.search(r'"point_2d"\s*:\s*(\[[^\]]*\])', ans)
            spot = ct.to_screen(m2[1]) if m2 else None
            steps.append({"look": look, "people_read": int(m[1]) if m else None, "people_real": real["n"], "done": real["done"], "label": label, "answer": ans, "sec": [s1, s2]})
            if label == "끝" or not spot:
                break
            page.mouse.click(*spot)
            log.append(label)
            page.wait_for_timeout(150)
        s = page.evaluate("S")
        ok = s["done"] and (s["day"], s["time"], s["n"]) == (day, hour, people)
        rows.append({"job": j, "task": [day, hour, people], "ok": ok, "state": s, "steps": steps})
        OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
        page.close()
        print("G 따로 읽기", (day, hour, people), "성공" if ok else "실패", s["n"], "명", [x["label"] for x in steps], flush=True)
    read = [x["people_read"] == x["people_real"] for r in rows for x in r["steps"] if not x["done"]]
    print("G 따로 읽기", sum(r["ok"] for r in rows), "/", len(rows), "· 인원을 맞게 읽은 횟수", sum(read), "/", len(read), flush=True)
    browser.close()
