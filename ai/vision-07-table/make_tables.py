"""시험용 표 만들기. 문화센터 시간표 10장(합친 칸과 빈칸이 있음), 비교용으로 꽉 찬 시간표 10장, 긴 재고표 5개와 문제를 만듭니다.
실행: python make_tables.py <일반 굵기 ttf> <굵은 ttf>  → pdf/, docs.json   (글에서는 Noto Sans KR을 썼습니다)"""
import json
import os
import random
import sys

W, H = 595, 842                                                   # A4, 1/72인치 단위
DAYS = ["월", "화", "수", "목", "금"]
HOURS = ["9시", "10시", "11시", "13시", "14시", "15시", "16시"]
CLASSES = ["요가", "수영", "서예", "도예", "기타", "합창", "탁구", "바둑", "사진", "독서", "댄스", "영어"]
SHOPS = ["서울점", "부산점", "대전점", "광주점", "제주점"]
ITEMS = ["머그컵", "유리컵", "텀블러", "접시", "대접", "수저", "냄비", "주전자", "도마", "국자", "쟁반", "물병", "수건", "비누", "칫솔", "치약", "빗자루", "걸레", "바구니", "우산",
         "양말", "장갑", "모자", "목도리", "가방", "지갑", "공책", "연필", "지우개", "가위", "풀", "달력"]


def full_timetable(k):
    """비교용: 빈칸도 합친 칸도 없는 시간표"""
    r = random.Random(800 + k)
    grid = [[None] * 5 for _ in HOURS]
    for i in range(7):
        for j in range(5):
            near = {grid[i][x] for x in range(j)} | {grid[y][j] for y in range(max(0, i - 1), i)}      # 한 줄에 같은 수업이 두 번 나오지 않습니다
            grid[i][j] = r.choice([n for n in CLASSES if n not in near])
    qa = [{"type": "꽉 찬 표", "q": f"{DAYS[j]}요일 {HOURS[i]}에 하는 수업은 무엇인가요?", "a": grid[i][j]} for i, j in r.sample([(i, j) for i in range(7) for j in range(5)], 8)]
    return {"id": k, "cells": [[i, j, 1, 1, grid[i][j]] for i in range(7) for j in range(5)], "grid": grid, "qa": qa}


def timetable(k):
    """grid[시간][요일] = 수업 이름 또는 None(빈칸). cells는 [시간, 요일, 세로 칸 수, 가로 칸 수, 이름]입니다."""
    r = random.Random(700 + k)
    grid, cells = [[None] * 5 for _ in HOURS], []
    free = lambda i, j: all(not (c[0] <= i < c[0] + c[2] and c[1] <= j < c[1] + c[3]) for c in cells)
    tall = r.sample([(i, j) for i in (0, 1, 3, 4, 5) for j in range(5)], 25)          # 두 시간짜리 수업 (점심시간은 넘지 않음)
    for i, j in tall:
        if sum(c[2] == 2 for c in cells) < 4 and free(i, j) and free(i + 1, j):
            cells.append([i, j, 2, 1, ""])
    for i, j in r.sample([(i, j) for i in range(7) for j in range(4)], 28):              # 이틀에 걸친 수업 한 개
        if free(i, j) and free(i, j + 1):
            cells.append([i, j, 1, 2, ""])
            break
    rest = [(i, j) for i in range(7) for j in range(5) if free(i, j)]
    blanks = r.sample(rest, 8)
    cells += [[i, j, 1, 1, None if (i, j) in blanks else ""] for i, j in rest]
    for c in sorted(cells):
        if c[4] == "":
            around = {grid[i][j] for i in range(max(0, c[0] - 1), min(7, c[0] + c[2] + 1)) for j in range(max(0, c[1] - 1), min(5, c[1] + c[3] + 1))}
            c[4] = r.choice([n for n in CLASSES if n not in around])                       # 맞닿은 칸과는 이름이 다릅니다
            for i in range(c[0], c[0] + c[2]):
                for j in range(c[1], c[1] + c[3]):
                    grid[i][j] = c[4]
    single = [(c[0], c[1]) for c in cells if c[2] * c[3] == 1 and c[4]]
    second = [(c[0] + c[2] - 1, c[1] + c[3] - 1) for c in cells if c[2] * c[3] == 2]       # 합친 칸의 둘째 시간(또는 둘째 날)
    qa = [{"type": t, "q": f"{DAYS[j]}요일 {HOURS[i]}에 하는 수업은 무엇인가요?", "a": grid[i][j] or "빈칸"}
          for t, pool, n in (("한 칸", single, 3), ("빈칸", blanks, 2), ("합친 칸", second, 3)) for i, j in r.sample(pool, n)]
    return {"id": k, "cells": sorted(cells, key=lambda c: c[:2]), "grid": grid, "qa": qa}


def stock(k):
    r = random.Random(900 + k)
    rows = [[n, *r.sample(range(10, 100), 5)] for n in r.sample(ITEMS, 30)]
    qa = [{"type": "재고", "item": rows[i][0], "q": f"'{rows[i][0]}'의 {SHOPS[j]} 재고는 몇 개인가요?", "a": str(rows[i][1 + j])}
          for i, j in zip(r.sample(range(10, 30), 10), [0, 1, 2, 3, 4] * 2)]              # 머리글에서 먼 11번째 줄부터 묻습니다
    return {"id": k, "rows": rows, "qa": qa}


def draw_timetable(path, d):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(W, 420), invariant=1)
    x0, y0, cw, ch, tw = 50, 330, 87, 38, 60
    c.setFont("B", 17); c.drawString(x0, 375, f"동이문화센터 {d['id'] + 1}월 시간표")
    c.setFillGray(.93); c.rect(x0, y0 - ch, tw + cw * 5, ch, stroke=0, fill=1); c.setFillGray(0); c.setLineWidth(.8)
    def box(x, y, w, h, s, font):
        c.rect(x, y - h, w, h)
        if s:
            c.setFont(font, 13); c.drawCentredString(x + w / 2, y - h / 2 - 4.5, s)
    box(x0, y0, tw, ch, "시간", "B")
    for j, s in enumerate(DAYS): box(x0 + tw + cw * j, y0, cw, ch, s, "B")
    for i, s in enumerate(HOURS):
        box(x0, y0 - ch - i * 34, tw, 34, s, "B")
        for a, j, h, w, name in d["cells"]:
            if a == i: box(x0 + tw + cw * j, y0 - ch - i * 34, cw * w, 34 * h, name, "R")
    c.save()


def draw_stock(path, d):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(W, H), invariant=1)
    c.setFont("B", 17); c.drawString(50, 790, f"동이상사 재고표 {d['id'] + 1}호")
    for i, row in enumerate([["품목", *SHOPS], *d["rows"]]):
        for j, s in enumerate(row):
            x, w = (50, 120) if j == 0 else (170 + 75 * (j - 1), 75)
            c.rect(x, 745 - i * 23, w, 23); c.setFont("B" if i == 0 else "R", 11); c.drawCentredString(x + w / 2, 752.5 - i * 23, str(s))
    c.save()


if __name__ == "__main__":
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont("R", sys.argv[1])); pdfmetrics.registerFont(TTFont("B", sys.argv[2]))
    os.makedirs("pdf", exist_ok=True)
    data = {"time": [timetable(k) for k in range(10)], "stock": [stock(k) for k in range(5)], "full": [full_timetable(k) for k in range(10)]}
    for d in data["time"]: draw_timetable(f"pdf/time{d['id']}.pdf", d)
    for d in data["full"]: draw_timetable(f"pdf/full{d['id']}.pdf", d)
    for d in data["stock"]: draw_stock(f"pdf/stock{d['id']}.pdf", d)
    json.dump(data, open("docs.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("시간표", len(data["time"]), "꽉 찬 시간표", len(data["full"]), "재고표", len(data["stock"]), "문제", sum(len(d["qa"]) for v in data.values() for d in v))
