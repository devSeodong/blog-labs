"""Vision AI 뚜껑 열기 6편(PDF) 실험. 같은 보고서를 글로 뽑아서 / 사진으로 찍어서 같은 모델에게 준다.
준비: ollama pull qwen3-vl:4b-instruct, pip install pypdf pypdfium2 pillow
실행: python experiments.py → results.json (중간에 끊겨도 이어서 실행)"""
import base64, io, json, os, re, time, urllib.request
import pypdfium2 as pdfium
from pypdf import PdfReader

MODEL = "qwen3-vl:4b-instruct"; OUT = "results.json"
DOCS = json.load(open("docs.json", encoding="utf-8"))
# 조건 이름: (글을 뽑을 PDF, 사진으로 만들 PDF)
CONDS = {"글:text": ("text", None), "글:rows": ("rows", None), "글:nomap": ("nomap", None), "글:scan": ("scan", None), "글:ocr": ("ocr", None),
         "사진:text": (None, "text"), "사진:scan": (None, "scan"), "둘다:text": ("text", "text"), "둘다:ocr": ("ocr", "ocr")}

def text_of(name, k): return PdfReader(f"pdf/{name}{k}.pdf").pages[0].extract_text().strip()
def photo_of(name, k, dpi=150):
    b = io.BytesIO(); pdfium.PdfDocument(f"pdf/{name}{k}.pdf")[0].render(scale=dpi / 72).to_pil().convert("RGB").save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()

def ask(q, text=None, photo=None):
    """문서와 질문을 한 메시지로 보내고 (답, 읽은 토큰 수, 걸린 초)를 돌려준다."""
    head = f"다음은 PDF에서 뽑은 글입니다.\n\"\"\"\n{text}\n\"\"\"\n" if text is not None else ""
    msg = {"role": "user", "content": head + f"이 문서를 보고 질문에 답하세요. 문서에서 알 수 없으면 '모름'이라고만 답하세요.\n{q}"}
    if photo: msg["images"] = [photo]
    body = {"model": MODEL, "messages": [msg], "stream": False, "options": {"temperature": 0, "seed": 7, "num_predict": 30, "num_ctx": 8192}}
    t = time.time(); rq = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    j = json.load(urllib.request.urlopen(rq, timeout=600))
    return j["message"]["content"].strip(), j.get("prompt_eval_count"), round(time.time() - t, 2)

def right(ans, a):
    if a.isdigit():
        m = re.findall(r"\d[\d,]*", ans); return bool(m) and m[0].replace(",", "") == a
    return a in ans

if __name__ == "__main__":
    R = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"model": MODEL}
    for c, (t, p) in CONDS.items():
        if c in R: continue
        rows = []
        for d in DOCS:
            tx = text_of(t, d["id"]) if t else None; ph = photo_of(p, d["id"]) if p else None
            for x in d["qa"]:
                s, tok, sec = ask(x["q"], tx, ph)
                rows.append({"doc": d["id"], "q": x["q"], "kind": x["kind"], "a": x["a"], "ans": s, "ok": right(s, x["a"]), "unknown": "모름" in s, "tok": tok, "sec": sec})
        R[c] = {"score": {k: [sum(r["ok"] for r in rows if r["kind"] == k), sum(r["kind"] == k for r in rows)] for k in ("글", "그래프")},
                "unknown": sum(r["unknown"] for r in rows), "tok": rows[0]["tok"], "sec": round(sum(r["sec"] for r in rows) / len(rows), 2), "rows": rows}
        json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(c, {k: v for k, v in R[c].items() if k != "rows"}, flush=True)
    print("DONE")
