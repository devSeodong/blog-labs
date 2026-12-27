"""앞 실험에서 실패한 두 가지를 나눠서 다시 시켜 봅니다. click_test.py를 먼저 실행하세요.
실행: python followup.py → followup.json

E  '뜻'으로 부탁했을 때: 한 번에 좌표 묻기 vs 누를 버튼의 글자를 먼저 고르고, 그 글자의 좌표를 따로 묻기
F  3명 이상 예약: 원래 지시문 vs 누를 곳을 답하기 전에 지금 화면의 날짜, 시간, 인원을 먼저 읽게 한 지시문
"""
import json
import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

import click_test as ct
import pages

OUT = Path("followup.json")
R = json.loads(OUT.read_text()) if OUT.exists() else {"model": ct.MODEL, "E": [], "F": []}
NAME = '화면에서 {t}을 고르려고 합니다. 그 버튼에 적힌 글자를 화면에 보이는 그대로 JSON으로만 답하세요. 형식: {{"label": "글자"}}'
READ = ct.STEP.replace('형식: {{"label": "누를 버튼의 글자", "point_2d": [x, y]}}',
                       '먼저 지금 화면에서 선택된 날짜, 시간, 인원을 읽고 할 일과 비교한 다음 누를 곳을 정하세요.\n'
                       '형식: {{"now": "지금 화면의 날짜, 시간, 인원", "label": "누를 버튼의 글자", "point_2d": [x, y]}}')
JOBS = [j for j in ct.JOBS if j[2] >= 3] + [(26, 13, 3), (29, 15, 4), (30, 18, 5), (31, 14, 5), (28, 12, 3)]


def save():
    OUT.write_text(json.dumps(R, ensure_ascii=False, indent=1))


def run_e(tab):
    seen = {r["seed"] for r in R["E"]}
    for seed in range(15):
        if seed in seen:
            continue
        page = tab()
        html, target = pages.admin_page(seed, "뜻")
        page.set_content(html)
        im, box = ct.shot(page), ct.goal_box(page)
        one, s1 = ct.ask(ct.POINT.format(t=target), im)
        name, s2 = ct.ask(NAME.format(t=target), im)
        label = (re.search(r'"label"\s*:\s*"([^"]*)"', name) or [0, name])[1]
        two, s3 = ct.ask(ct.POINT.format(t=f"'{label}' 버튼"), im)
        R["E"].append({"seed": seed, "once": ct.inside(ct.to_screen(one), box), "label": label, "twice": ct.inside(ct.to_screen(two), box), "answers": [one, name, two], "sec": [s1, s2, s3]})
        save()
        page.close()
    print("E 한 번에", sum(r["once"] for r in R["E"]), "/ 나눠서", sum(r["twice"] for r in R["E"]), "/ 고른 글자", sorted({r["label"] for r in R["E"]}), flush=True)


def run_f(tab):
    seen = {(r["job"], r["how"]) for r in R["F"]}
    for how, prompt in (("원래", ct.STEP), ("먼저 읽기", READ)):
        for j, (day, hour, people) in enumerate(JOBS):
            if (j, how) in seen:
                continue
            page = tab()
            page.set_content(pages.booking_page(False))
            task, log, steps = f"식당을 12월 {day}일 {hour}:00, {people}명으로 예약하기 (인원은 1명에서 시작)", [], []
            for _ in range(14):
                ans, sec = ct.ask(prompt.format(task=task, log=", ".join(log) or "없음"), ct.shot(page), 160)
                label = (re.search(r'"label"\s*:\s*"([^"]*)"', ans) or [0, "?"])[1]
                m = re.search(r'"point_2d"\s*:\s*(\[[^\]]*\])', ans)
                spot = ct.to_screen(m[1]) if m else None
                steps.append({"label": label, "answer": ans, "sec": sec})
                if label == "끝" or not spot:
                    break
                page.mouse.click(*spot)
                log.append(label)
                page.wait_for_timeout(150)
            s = page.evaluate("S")
            good = s["done"] and (s["day"], s["time"], s["n"]) == (day, hour, people)
            R["F"].append({"job": j, "how": how, "task": [day, hour, people], "ok": good, "state": s, "steps": steps})
            save()
            page.close()
            print("F", how, (day, hour, people), "성공" if good else "실패", s["n"], "명", [x["label"] for x in steps], flush=True)
    for how in ("원래", "먼저 읽기"):
        got = [r["ok"] for r in R["F"] if r["how"] == how]
        print("F", how, sum(got), "/", len(got), flush=True)


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        context = browser.new_context(viewport={"width": pages.W, "height": pages.H})
        run_e(context.new_page)
        run_f(context.new_page)
        browser.close()
