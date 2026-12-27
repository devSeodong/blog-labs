"""시험용 PDF 60개와 문제 480개를 만듭니다.
실행: python make_pdfs.py <한글 ttf 글꼴>  → pdf/, questions.json   (글에서는 Noto Sans KR을 썼습니다)

문서 하나에 사업 10개의 숫자가 들어 있고, 같은 내용을 배치만 바꿔 여섯 종류로 저장합니다.
lined   선이 있는 표          open    선이 없는 표
blank   선이 있고 빈칸이 섞인 표   merged  제목이 두 줄이고 칸을 합친 표
prose   두 단으로 나뉜 글       scan    lined를 종이에 뽑아 스캔한 것처럼 만든 사진"""
import io
import json
import os
import random
import sys

import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

W, H = 595, 842
KINDS = ["lined", "open", "blank", "merged", "prose", "scan"]
NAMES = ["청년 창업 지원", "골목 상권 살리기", "마을 도서관 운영", "어르신 돌봄", "공공 자전거", "전통 시장 배송", "야간 학교", "빈집 고치기", "하천 산책로 정비",
         "소상공인 교육", "우리 동네 텃밭", "작은 음악회", "안심 귀가 동행", "재활용 정거장", "아이 놀이터 점검", "한글 교실"]
TEAMS = ["경제과", "문화과", "복지과", "환경과"]
COLS = {"flat": ["신청", "선정", "완료", "예산"], "merged": ["상반기 신청", "상반기 완료", "하반기 신청", "하반기 완료"]}


def make_doc(k):
    r = random.Random(100 + k)
    nums = r.sample(range(101, 1000), 40)                         # 한 문서 안에서 같은 숫자가 두 번 나오지 않습니다
    rows = [{"name": n, "v": nums[i * 4:i * 4 + 4]} for i, n in enumerate(r.sample(NAMES, 10))]
    cut = [0, 3, 5, 8, 10]                                        # 부서마다 사업 3, 2, 3, 2개
    for t, a, b in zip(r.sample(TEAMS, 4), cut, cut[1:]):
        for row in rows[a:b]:
            row["team"] = t
    blanks = r.sample([(i, j) for i in range(10) for j in range(4)], 8)
    return {"id": k, "rows": rows, "blanks": blanks}


def make_questions(d, kind):
    r = random.Random(f"{d['id']}-{'lined' if kind in ('open', 'scan', 'prose') else kind}")   # 내용이 같은 문서에는 같은 문제를 냅니다
    cols, rows = COLS["merged" if kind == "merged" else "flat"], d["rows"]
    empty = [tuple(b) for b in d["blanks"]] if kind == "blank" else []
    full = [(i, j) for i in range(10) for j in range(4) if (i, j) not in empty]
    ask = r.sample(empty, 2) + r.sample(full, 3) if empty else r.sample(full, 5)
    qa = [{"type": "빈칸" if (i, j) in empty else "찾기", "row": i, "col": j, "q": f"'{rows[i]['name']}' 사업의 {cols[j]} 값은 얼마인가요?",
           "a": "빈칸" if (i, j) in empty else str(rows[i]["v"][j])} for i, j in ask]
    i, j = r.choice([c for c in full if c not in ask])
    qa.append({"type": "거꾸로", "row": i, "col": j, "q": f"{cols[j]} 값이 {rows[i]['v'][j]}인 사업의 이름은 무엇인가요?", "a": rows[i]["name"]})
    j = r.randrange(4)
    best = max((c for c in full if c[1] == j), key=lambda c: rows[c[0]]["v"][j])[0]
    qa.append({"type": "비교", "row": best, "col": j, "q": f"{cols[j]} 값이 가장 큰 사업의 이름은 무엇인가요?", "a": rows[best]["name"]})
    if kind == "merged":
        i = r.choice([1, 2, 4, 6, 7, 9])                          # 합친 칸의 첫 줄이 아닌 사업
        qa.append({"type": "합친 칸", "row": i, "col": -1, "q": f"'{rows[i]['name']}' 사업을 맡은 부서는 어디인가요?", "a": rows[i]["team"]})
    else:
        i, j = r.choice([c for c in full if c not in ask])
        qa.append({"type": "찾기", "row": i, "col": j, "q": f"'{rows[i]['name']}' 사업의 {cols[j]} 값은 얼마인가요?", "a": str(rows[i]["v"][j])})
    return [{"doc": d["id"], "kind": kind, **q} for q in qa]


def table(c, d, kind):
    rows, y0, rh = d["rows"], 700, 34
    merged = kind == "merged"
    xs = [50, 115, 265, 335, 405, 475, 545] if merged else [50, 225, 305, 385, 465, 545]
    top = y0 + (rh if merged else 0)
    mid = lambda a, b: (a + b) / 2
    put = lambda s, a, b, y: (c.setFont("R", 11.5), c.drawCentredString(mid(a, b), y - rh / 2 - 4, s))
    if merged:
        put("부서", xs[0], xs[1], top - rh / 2); put("사업", xs[1], xs[2], top - rh / 2)
        put("상반기", xs[2], xs[4], top); put("하반기", xs[4], xs[6], top)
        for j, s in enumerate(["신청", "완료", "신청", "완료"]):
            put(s, xs[2 + j], xs[3 + j], y0)
    else:
        put("사업", xs[0], xs[1], y0)
        for j, s in enumerate(COLS["flat"]):
            put(s, xs[1 + j], xs[2 + j], y0)
    first, n = y0 - rh, 2 if merged else 1
    for i, row in enumerate(rows):
        y = first - i * rh
        if merged and (i == 0 or rows[i - 1]["team"] != row["team"]):
            size = sum(r["team"] == row["team"] for r in rows)
            put(row["team"], xs[0], xs[1], y - (size - 1) * rh / 2)
        c.setFont("R", 11.5); c.drawString(xs[n - 1] + 10, y - rh / 2 - 4, row["name"])
        for j, v in enumerate(row["v"]):
            if not (kind == "blank" and (i, j) in map(tuple, d["blanks"])):
                put(str(v), xs[n + j], xs[n + 1 + j], y)
    if kind == "open":
        return
    c.setLineWidth(.8); bottom = first - 10 * rh
    for i in range(11):
        y = first - i * rh
        x = xs[1] if merged and 0 < i < 10 and rows[i - 1]["team"] == rows[i]["team"] else xs[0]
        c.line(x, y, xs[-1], y)
    c.line(xs[0], top, xs[-1], top)
    if merged:
        c.line(xs[2], y0, xs[-1], y0)
    for k, x in enumerate(xs):
        c.line(x, y0 if merged and k in (3, 5) else top, x, bottom)


def prose(c, d):
    f, size, width = "R", 11.5, 232
    for side, x in ((d["rows"][:5], 50), (d["rows"][5:], 313)):
        y = 690
        for row in side:
            a, b, e, m = row["v"]
            text, line = f"{row['name']} 사업은 신청 {a}건, 선정 {b}건이었습니다. 이 가운데 완료는 {e}건이고 예산은 {m}만 원입니다.", ""
            for word in text.split():                             # 단 너비에 맞춰 낱말 단위로 줄을 바꿉니다
                if pdfmetrics.stringWidth(f"{line} {word}", f, size) > width:
                    c.setFont(f, size); c.drawString(x, y, line); y -= 21; line = ""
                line = f"{line} {word}".strip()
            c.setFont(f, size); c.drawString(x, y, line); y -= 36


def save(path, d, kind):
    c = canvas.Canvas(path, pagesize=(W, H), invariant=1)
    c.setFont("R", 18); c.drawString(50, 770, f"동이시 사업 현황 {d['id'] + 1}호")
    prose(c, d) if kind == "prose" else table(c, d, kind)
    c.save()


def render(path, dpi=150):
    return pdfium.PdfDocument(path)[0].render(scale=dpi / 72).to_pil().convert("RGB")


def scan(src, dst, seed):
    im = render(src, 200).rotate(0.7, resample=Image.BICUBIC, fillcolor="white")        # 살짝 기울고 얼룩진 종이
    a = np.asarray(im).astype("int16") + np.random.default_rng(seed).normal(-8, 12, (im.height, im.width, 1)).astype("int16")
    b = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).convert("L").save(b, "JPEG", quality=70)
    c = canvas.Canvas(dst, pagesize=(W, H), invariant=1); c.drawImage(ImageReader(b), 0, 0, W, H); c.save()


if __name__ == "__main__":
    pdfmetrics.registerFont(TTFont("R", sys.argv[1]))
    os.makedirs("pdf", exist_ok=True)
    docs = [make_doc(k) for k in range(10)]
    qs = []
    for d in docs:
        for kind in KINDS:
            p = f"pdf/{kind}{d['id']}.pdf"
            scan(f"pdf/lined{d['id']}.pdf", p, d["id"]) if kind == "scan" else save(p, d, kind)
            qs += make_questions(d, kind)
    json.dump({"docs": docs, "questions": qs}, open("questions.json", "w"), ensure_ascii=False, indent=1)
    print(len(docs) * len(KINDS), "개 PDF,", len(qs), "문제")
