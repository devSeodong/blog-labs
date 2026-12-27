"""같은 PDF 60개를 네 가지 방법으로 글로 바꿔 contexts.json에 저장합니다. (다섯 번째 방법인 '사진'은 글로 바꾸지 않고 bench.py가 바로 찍습니다)
준비: pip install -r requirements.txt, tesseract와 한국어 데이터(tesseract-ocr-kor)

text    pypdf               PDF에 저장된 글자를 저장된 순서대로 꺼냅니다
layout  pdfplumber          글자의 좌표를 보고 칸 간격을 띄어쓰기로 흉내 냅니다
md      pymupdf4llm         표를 찾아 마크다운 표로 바꿉니다 (글자가 없는 쪽은 스스로 OCR을 씁니다)
ocr     Tesseract           300dpi 사진에서 표의 선을 지운 뒤 글자를 읽습니다
answer  정답에서 바로 만든 표     읽기 실수가 없을 때 LLM이 몇 점인지 보는 기준입니다"""
import contextlib
import io
import json
import re
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
import pdfplumber
import pypdf
import pypdfium2 as pdfium
import pytesseract

from make_pdfs import COLS, KINDS


def read_text(path):
    return pypdf.PdfReader(path).pages[0].extract_text().strip()


def read_layout(path):
    with pdfplumber.open(path) as f:
        lines = f.pages[0].extract_text(layout=True).split("\n")
    return "\n".join(s.rstrip() for s in lines if s.strip())


def read_md(path):
    with contextlib.redirect_stdout(io.StringIO()):
        import pymupdf4llm
        return pymupdf4llm.to_markdown(path, ocr_language="kor").strip()


def erase_lines(gray):
    """가로나 세로로 90픽셀 넘게 이어진 검은 부분을 표의 선으로 보고 하얗게 지웁니다."""
    ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 90), "uint8")) | cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((90, 1), "uint8"))
    out = gray.copy()
    out[cv2.dilate(lines, np.ones((5, 5), "uint8")) > 0] = 255
    return out


def read_ocr(path, erase=True):
    gray = np.array(pdfium.PdfDocument(path)[0].render(scale=300 / 72).to_pil().convert("L"))
    text = pytesseract.image_to_string(erase_lines(gray) if erase else gray, lang="kor", config="--psm 6")
    return "\n".join(s for s in text.split("\n") if s.strip())


def answer_table(d, kind):
    blanks = [tuple(b) for b in d["blanks"]] if kind == "blank" else []
    head = ["부서", "사업", *COLS["merged"]] if kind == "merged" else ["사업", *COLS["flat"]]
    body = [([r["team"]] if kind == "merged" else []) + [r["name"]] + ["빈칸" if (i, j) in blanks else str(v) for j, v in enumerate(r["v"])] for i, r in enumerate(d["rows"])]
    return "\n".join("|" + "|".join(r) + "|" for r in [head, ["---"] * len(head), *body])


def kept(d, kind, text):
    """문서에 적힌 숫자 가운데 몇 개가 글에 온전히 남았는지 셉니다."""
    blanks = [tuple(b) for b in d["blanks"]] if kind == "blank" else []
    nums = [str(v) for i, r in enumerate(d["rows"]) for j, v in enumerate(r["v"]) if (i, j) not in blanks]
    found = set(re.findall(r"\d+", text))
    return [sum(n in found for n in nums), len(nums)]


def read_all(job):
    d, kind = job
    p = f"pdf/{kind}{d['id']}.pdf"
    out = {"text": read_text(p), "layout": read_layout(p), "md": read_md(p), "ocr": read_ocr(p), "answer": answer_table(d, kind)}
    return f"{kind}{d['id']}", out, {**{m: kept(d, kind, t) for m, t in out.items()}, "ocr_lines": kept(d, kind, read_ocr(p, erase=False))}


if __name__ == "__main__":
    docs = json.load(open("questions.json"))["docs"]
    with ProcessPoolExecutor(4) as ex:
        done = list(ex.map(read_all, [(d, k) for k in KINDS for d in docs]))
    json.dump({n: c for n, c, _ in done}, open("contexts.json", "w"), ensure_ascii=False, indent=1)
    total = {k: {m: [sum(s[m][i] for n, _, s in done if n[:-1] == k) for i in (0, 1)] for m in done[0][2]} for k in KINDS}
    json.dump(total, open("kept.json", "w"), indent=1)
    for k in KINDS:
        print(k.ljust(7), "  ".join(f"{m} {a}/{b}" for m, (a, b) in total[k].items()))
