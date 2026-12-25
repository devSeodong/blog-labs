"""글에 실은 실행 화면 2개를 다시 만듭니다.
실행: python show.py 추출    똑같이 보이는 PDF 네 개에서 글자를 뽑은 결과 (모델 없이 실행)
      python show.py 질문    보고서 1호를 글로 줄 때와 사진으로 줄 때의 답 (Ollama를 그 자리에서 실행)"""
import json, os, sys
from experiments import DOCS, ask, photo_of, right, text_of

TTY = sys.stdout.isatty()
def paint(s, code): return f"\033[{code}m{s}\033[0m" if TTY else s
def clean(s): return "".join(ch if ch.isprintable() else "□" for ch in s)

def extract():
    for name, label in (("text", "보통 PDF"), ("rows", "가로줄 순서로 그린 PDF"), ("nomap", "글자 지도를 뺀 PDF"), ("scan", "스캔 PDF")):
        lines = text_of(name, 0).split("\n") if text_of(name, 0) else []
        print(paint(f"[{name}0.pdf] {label}", 1) + f"   {os.path.getsize(f'pdf/{name}0.pdf'):,}바이트, 뽑힌 글자 {sum(map(len, lines))}개")
        for s in lines[3:7]: print("   " + clean(s))
        if not lines: print("   (없음)")

def question():
    d = DOCS[0]; tx, ph = text_of("text", 0), photo_of("text", 0)
    score = [0, 0]
    for x in d["qa"]:
        a, b = ask(x["q"], tx)[0], ask(x["q"], None, ph)[0]
        print(paint(x["q"].split("? ")[0] + "?", 1) + f"  (정답 {x['a']})")
        for i, (n, s) in enumerate((("글로  ", a), ("사진으로", b))):
            ok = right(s, x["a"]); score[i] += ok
            print(f"   {n}  " + paint(f"{s}  {'맞음' if ok else '틀림'}", 32 if ok else 31))
    print(paint(f"맞힌 수: 글로 {score[0]}/8, 사진으로 {score[1]}/8", 1))

{"추출": extract, "질문": question}[sys.argv[1] if len(sys.argv) > 1 else "추출"]()
