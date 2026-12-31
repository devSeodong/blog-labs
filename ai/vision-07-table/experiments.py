"""Vision AI 뚜껑 열기 7편(표) 실험. 같은 표를 다른 모양으로 적어 같은 모델에게 주고 같은 문제를 냅니다.
준비: ollama pull qwen3-vl:4b-instruct, pip install pypdfium2 pillow
실행: python experiments.py → results.json (중간에 끊기면 이어서 합니다)"""
import base64
import io
import json
import os
import re
import urllib.request

import pypdfium2 as pdfium

MODEL = "qwen3-vl:4b-instruct"
DOCS, CTX = json.load(open("docs.json", encoding="utf-8")), json.load(open("contexts.json", encoding="utf-8"))
TIME = ["text", "ocr", "boxes", "html", "filled", "photo", "copy"]   # copy: 사진을 보고 모델이 직접 옮겨 적은 표를 다시 줌
FULL = ["ocr", "filled", "photo"]                                 # 빈칸도 합친 칸도 없는 시간표 (비교용)
STOCK = ["cut", "header", "whole"]
RULE = {"time": "이 시간표를 보고 질문에 답하세요. 수업 이름만 쓰세요. 그 시간에 수업이 없으면 '빈칸'이라고만 답하세요.",
        "stock": "이 자료를 보고 질문에 답하세요. 숫자만 쓰세요. 자료만으로 알 수 없으면 '모름'이라고만 답하세요."}
HINT = "글자마다 종이에서의 자리를 [왼쪽, 위, 오른쪽, 아래] 순서로 적었습니다. 종이의 가로와 세로는 각각 0부터 1000까지입니다.\n"


def photo(k, kind="time", dpi=150):
    b = io.BytesIO()
    pdfium.PdfDocument(f"pdf/{kind}{k}.pdf")[0].render(scale=dpi / 72).to_pil().convert("RGB").save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()


def ask(kind, q, text=None, image=None, hint=""):
    head = f'다음은 문서에서 뽑은 내용입니다.\n{hint}"""\n{text}\n"""\n' if text is not None else ""
    return chat(f"{head}{RULE[kind]}\n{q}", image)


def chat(text, image=None, n=30):
    """(답, 읽은 토큰 수)를 돌려줍니다."""
    msg = {"role": "user", "content": text, **({"images": [image]} if image else {})}
    body = {"model": MODEL, "messages": [msg], "stream": False, "options": {"temperature": 0, "seed": 7, "num_predict": n, "num_ctx": 8192}}
    rq = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    j = json.load(urllib.request.urlopen(rq, timeout=600))
    return j["message"]["content"].strip(), j.get("prompt_eval_count")


COPY = """이 시간표를 마크다운 표로 옮겨 적으세요. 설명 없이 표만 쓰세요.
- 첫 줄은 시간, 월, 화, 수, 목, 금입니다.
- 여러 칸을 합친 칸은 해당하는 칸마다 같은 이름을 반복해서 적으세요.
- 비어 있는 칸에는 '빈칸'이라고 적으세요."""

COPIES = {}                                                       # 시간표 번호 → 모델이 옮겨 적은 표


def ask_time(k, how, q, kind="time"):
    if how == "photo":
        return ask("time", q, image=photo(k, kind))
    if how == "copy":
        if k not in COPIES: COPIES[k] = chat(COPY, photo(k), 700)[0]
        return ask("time", q, COPIES[k])
    return ask("time", q, CTX[kind][k][how], hint=HINT if how == "boxes" else "")


def right(ans, a):
    if a.isdigit():
        return re.findall(r"\d+", ans) == [a]
    return re.sub(r"[\s.'\"]", "", ans) == a


if __name__ == "__main__":
    R = json.load(open("results.json", encoding="utf-8")) if os.path.exists("results.json") else {"model": MODEL, "time": [], "stock": []}
    R.setdefault("full", [])
    done = {(kind, r["how"], r["doc"]) for kind in ("time", "stock", "full") for r in R[kind]}
    for kind, hows in (("time", TIME), ("stock", STOCK), ("full", FULL)):
        for how in hows:
            for d in DOCS[kind]:
                if (kind, how, d["id"]) in done: continue
                for x in d["qa"]:
                    if kind != "stock":
                        s, tok = ask_time(d["id"], how, x["q"], kind)
                    else:
                        c = CTX["stock"][d["id"]]
                        s, tok = ask("stock", x["q"], c["whole"] if how == "whole" else c["by_item"][x["item"]][how])
                    R[kind].append({"how": how, "doc": d["id"], **x, "ans": s, "ok": right(s, x["a"]), "tok": tok})
                if how == "copy": R.setdefault("copies", {})[str(d["id"])] = COPIES[d["id"]]      # 옮겨 적은 표도 남깁니다
                json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            rows = [r for r in R[kind] if r["how"] == how]
            print(kind, how, {t: f"{sum(r['ok'] for r in rows if r['type'] == t)}/{sum(r['type'] == t for r in rows)}" for t in dict.fromkeys(r["type"] for r in rows)},
                  "모름", sum("모름" in r["ans"] for r in rows), "토큰", round(sum(r["tok"] for r in rows) / len(rows)), flush=True)
    print("DONE")
