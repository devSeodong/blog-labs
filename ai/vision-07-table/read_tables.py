"""표를 읽어 LLM에게 줄 글을 만듭니다. → contexts.json
준비: pip install -r requirements.txt, tesseract와 한국어 데이터(tesseract-ocr-kor)
실행: python read_tables.py

시간표
  text    PDF에 저장된 글자를 저장된 순서대로 꺼냄 (pypdf)
  ocr     사진에서 글자를 찾아 읽고, 위에서 아래로 왼쪽에서 오른쪽으로 이어 붙임 (Tesseract)
  boxes   ocr과 같은 글자에 자리(왼쪽, 위, 오른쪽, 아래)를 0~1000으로 맞춰 함께 적음
  html    표의 선으로 칸을 찾고 글자를 칸에 넣은 HTML 표. 합친 칸은 rowspan, colspan으로 적음
  filled  html과 같은 칸을 바둑판으로 펼친 마크다운 표. 합친 칸은 이름을 반복하고 빈칸에는 '빈칸'이라고 적음
재고표
  cut     뽑은 글을 200글자마다 자른 조각 가운데 물어볼 품목이 든 조각
  header  표를 10줄씩 나누고 조각마다 제목과 머리글을 다시 붙인 것
  whole   자르지 않은 마크다운 표"""
import json

import cv2
import numpy as np
import pypdfium2 as pdfium
import pytesseract
from pypdf import PdfReader

from make_tables import SHOPS

DPI = 300


def page(path):
    return np.array(pdfium.PdfDocument(path)[0].render(scale=DPI / 72).to_pil().convert("L"))


def lines_of(gray):
    """90픽셀 넘게 이어진 검은 부분을 표의 선으로 봅니다."""
    ink = cv2.threshold(gray, 160, 255, cv2.THRESH_BINARY_INV)[1]
    return cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 90), "uint8")) | cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((90, 1), "uint8"))


def find_words(gray, lines):
    """글자 찾기(Text Detection): 선을 지우고, 가까운 획끼리 이어 붙여 낱말의 네모를 얻습니다."""
    ink = cv2.threshold(gray, 160, 255, cv2.THRESH_BINARY_INV)[1]
    ink[cv2.dilate(lines, np.ones((5, 5), "uint8")) > 0] = 0
    blob = cv2.dilate(ink, np.ones((9, 25), "uint8"))
    boxes = [tuple(s[:4]) for s in cv2.connectedComponentsWithStats(blob)[2][1:] if s[4] > 900]
    return ink, sorted((int(x), int(y), int(x + w), int(y + h)) for x, y, w, h in boxes)


def read_word(ink, b):
    """글자 읽기(Text Recognition): 네모 하나를 잘라 Tesseract에 줍니다."""
    x0, y0, x1, y1 = b
    crop = cv2.copyMakeBorder(255 - ink[y0:y1, x0:x1], 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)
    return pytesseract.image_to_string(crop, lang="kor", config="--psm 7").strip().replace(" ", "")


def rows_of(words):
    """읽는 순서: 높이가 비슷한 낱말을 한 줄로 묶고, 줄 안에서는 왼쪽부터 놓습니다."""
    out = []
    for w in sorted(words, key=lambda w: (w[0][1] + w[0][3]) / 2):
        mid = (w[0][1] + w[0][3]) / 2
        if out and mid - out[-1][0] < 30:
            out[-1][1].append(w)
        else:
            out.append([mid, [w]])
    return [sorted(r, key=lambda w: w[0][0]) for _, r in out]


def find_cells(lines):
    """표 구조 찾기: 선으로 둘러싸인 하얀 네모를 칸으로 보고, 칸의 변이 놓인 자리로 몇째 줄, 몇째 열인지 정합니다."""
    n, _, st, _ = cv2.connectedComponentsWithStats(255 - cv2.dilate(lines, np.ones((3, 3), "uint8")))
    h, w = lines.shape
    rect = [(int(x), int(y), int(x + a), int(y + b)) for x, y, a, b, s in st[1:] if s > 3000 and s > .9 * a * b and a < .9 * w and x > 0]
    def ruler(vals):
        out = []
        for v in sorted(vals):
            if not out or v - out[-1] > 40: out.append(v)
        return out
    xs, ys = ruler([r[0] for r in rect]), ruler([r[1] for r in rect])
    xe, ye = xs[1:] + [max(r[2] for r in rect)], ys[1:] + [max(r[3] for r in rect)]
    near = lambda v, arr: min(range(len(arr)), key=lambda i: abs(arr[i] - v))
    return [{"r": near(y0, ys), "c": near(x0, xs), "h": near(y1, ye) - near(y0, ys) + 1, "w": near(x1, xe) - near(x0, xs) + 1, "box": (x0, y0, x1, y1), "s": ""} for x0, y0, x1, y1 in rect]


def read_timetable(path):
    gray = page(path)
    lines = lines_of(gray)
    ink, boxes = find_words(gray, lines)
    words = [(b, read_word(ink, b)) for b in boxes]
    rows, cells = rows_of(words), find_cells(lines)
    H, W = gray.shape
    title = []
    for b, s in [w for r in rows for w in r]:
        x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        home = [c for c in cells if c["box"][0] < x < c["box"][2] and c["box"][1] < y < c["box"][3]]
        if home: home[0]["s"] += s
        else: title.append(s)
    title = " ".join(title)
    nr, nc = max(c["r"] + c["h"] for c in cells), max(c["c"] + c["w"] for c in cells)
    html, grid = [f"<p>{title}</p>", "<table>"], [["빈칸"] * nc for _ in range(nr)]
    for r in range(nr):
        tds = []
        for c in sorted((c for c in cells if c["r"] == r), key=lambda c: c["c"]):
            span = (f' rowspan="{c["h"]}"' if c["h"] > 1 else "") + (f' colspan="{c["w"]}"' if c["w"] > 1 else "")
            tds.append(f"<td{span}>{c['s']}</td>")
            for i in range(c["h"]):
                for j in range(c["w"]): grid[r + i][c["c"] + j] = c["s"] or "빈칸"
        html.append("<tr>" + "".join(tds) + "</tr>")
    md = [title, ""] + ["| " + " | ".join(g) + " |" for g in grid]
    md.insert(3, "|" + " --- |" * nc)
    pos = lambda b: [round(1000 * v / t) for v, t in zip(b, (W, H, W, H))]
    out = {"text": PdfReader(path).pages[0].extract_text().strip(), "ocr": "\n".join(" ".join(s for _, s in r) for r in rows),
           "boxes": "글자 [왼쪽, 위, 오른쪽, 아래]\n" + "\n".join(f"{s} {pos(b)}" for r in rows for b, s in r), "html": "\n".join(html + ["</table>"]), "filled": "\n".join(md)}
    return out, sorted(s for _, s in words), grid


def read_stock(d):
    raw = PdfReader(f"pdf/stock{d['id']}.pdf").pages[0].extract_text().strip()
    flat = " ".join(raw.split())
    parts = [flat[i:i + 200] for i in range(0, len(flat), 200)]
    line = lambda row: "| " + " | ".join(map(str, row)) + " |"
    top = [f"동이상사 재고표 {d['id'] + 1}호", "", line(["품목", *SHOPS]), "|" + " --- |" * 6]
    out = {}
    for q in d["qa"]:
        k = next(i for i, r in enumerate(d["rows"]) if r[0] == q["item"]) // 10 * 10
        need = q["item"] + " " + " ".join(str(v) for v in next(r for r in d["rows"] if r[0] == q["item"])[1:])
        cut = next((p for p in parts if need in p), None)                                # 숫자 다섯 개가 온전히 남은 조각
        out[q["item"]] = {"cut": cut or next(p for p in parts if q["item"] in p), "cut_ok": cut is not None, "header": "\n".join(top + [line(r) for r in d["rows"][k:k + 10]])}
    return {"whole": "\n".join(top + [line(r) for r in d["rows"]]), "parts": len(parts), "by_item": out}


if __name__ == "__main__":
    data = json.load(open("docs.json", encoding="utf-8"))
    ctx, right, total, same = {"time": [], "full": [], "stock": [read_stock(d) for d in data["stock"]]}, 0, 0, 0
    for kind, d in [(k, d) for k in ("time", "full") for d in data[k]]:
        out, words, grid = read_timetable(f"pdf/{kind}{d['id']}.pdf")
        truth = sorted(["동이문화센터", f"{d['id'] + 1}월", "시간표", "시간", "월", "화", "수", "목", "금", "9시", "10시", "11시", "13시", "14시", "15시", "16시"] + [c[4] for c in d["cells"] if c[4]])
        left = list(words)
        for s in truth:
            total += 1
            if s in left: left.remove(s); right += 1
            else: print("틀리게 읽음:", kind, d["id"], s)
        if left: print("  남은 것:", left)
        ok = [[c or "빈칸" for c in r] for r in d["grid"]] == [r[1:] for r in grid[1:]]
        same += ok; ctx[kind].append(out)
    print(f"낱말 {total}개 중 {right}개를 바르게 읽음, 시간표 {len(data['time'] + data['full'])}장 중 {same}개의 칸을 모두 바르게 복원")
    print("숫자가 잘리지 않은 조각:", sum(v["cut_ok"] for s in ctx["stock"] for v in s["by_item"].values()), "/ 50", [s["parts"] for s in ctx["stock"]])
    json.dump(ctx, open("contexts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
