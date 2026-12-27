"""같은 모델에게 같은 문제를 내고, 문서를 읽는 방법만 바꿔 점수를 잽니다.
준비: ollama pull qwen3-vl:4b-instruct, pip install pypdfium2 pillow
실행: python bench.py → results.json (중간에 끊기면 이어서 합니다)"""
import base64
import io
import json
import os
import re
import sys
import time
import urllib.request

import pypdfium2 as pdfium

MODEL = "qwen3-vl:4b-instruct"
METHODS = ["text", "layout", "md", "ocr", "photo", "both", "answer"]
RULE = "이 문서를 보고 질문에 답하세요. 답만 짧게 쓰세요. 묻는 칸이 비어 있으면 '빈칸'이라고만 답하세요."


def photo(path, dpi=150):
    b = io.BytesIO()
    pdfium.PdfDocument(path)[0].render(scale=dpi / 72).to_pil().convert("RGB").save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def ask(q, text=None, image=None):
    head = f'다음은 PDF에서 뽑은 글입니다.\n"""\n{text}\n"""\n' if text is not None else ""
    msg = {"role": "user", "content": f"{head}{RULE}\n{q}", **({"images": [image]} if image else {})}
    body = {"model": MODEL, "messages": [msg], "stream": False, "options": {"temperature": 0, "seed": 7, "num_predict": 40, "num_ctx": 8192}}
    rq = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    j = json.load(urllib.request.urlopen(rq, timeout=600))
    return j["message"]["content"].strip(), j.get("prompt_eval_count")


def right(answer, truth, docs_rows):
    """docs_rows는 그 문서의 사업 10개입니다."""
    if truth == "빈칸":
        return "빈칸" in answer
    if truth.isdigit():                                           # 질문을 따라 쓴 답도 있어 마지막 숫자를 답으로 봅니다
        nums = re.findall(r"\d+", answer.replace(",", ""))
        return bool(nums) and nums[-1] == truth and "빈칸" not in answer
    key = "team" if any(r["team"] == truth for r in docs_rows) else "name"
    return {r[key] for r in docs_rows if r[key] in answer} == {truth}      # 사업(부서) 이름을 하나만 말해야 정답입니다


if __name__ == "__main__":
    only = sys.argv[1:]                                           # 예: python bench.py lined0 → 문서 하나만 시험
    data, ctx = json.load(open("questions.json", encoding="utf-8")), json.load(open("contexts.json", encoding="utf-8"))
    rows = json.load(open("results.json", encoding="utf-8")) if os.path.exists("results.json") else []
    seen = {(r["method"], r["kind"], r["doc"]) for r in rows}
    start = time.time()
    for name, c in ctx.items():
        kind, k = name[:-1], int(name[-1])
        for m in METHODS:
            if (m, kind, k) in seen or (only and name not in only) or (m == "answer" and kind in ("open", "prose", "scan")):
                continue                                          # open·prose·scan은 lined와 내용과 문제가 같아 정답 표도 같습니다
            image = photo(f"pdf/{name}.pdf") if m in ("photo", "both") else None
            for q in data["questions"]:
                if q["doc"] == k and q["kind"] == kind:
                    a, tok = ask(q["q"], c["md"] if m == "both" else c.get(m), image)      # both는 마크다운과 사진을 함께 줍니다
                    rows.append({"method": m, **q, "answer": a, "ok": right(a, q["a"], data["docs"][k]["rows"]), "tokens": tok})
        json.dump(rows, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(name, len(rows), f"{time.time() - start:.0f}초", flush=True)
