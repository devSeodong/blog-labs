"""글에 실은 실행 화면을 보여 줍니다.
실행: python3 show.py 심부름 qwen 6 0 "생각 쓰기"          저장된 results.json을 출력 (모델, 심부름 종류, 번호, 방식)
      python3 show.py 휴무 qwen 0 "바로 행동"               A2의 심부름
      python3 show.py 멈추기 llama 0                         A3에서 '그대로'와 '반복이라고 알려 줌' 비교
      뒤에 --live를 붙이면 모델을 다시 불러 실행하고, 저장된 기록과 비교합니다"""
import json, sys, unicodedata
import store as S

HOWS = ("그대로", "반복이라고 알려 줌")
LIVE = "--live" in sys.argv; A = [a for a in sys.argv[1:] if a != "--live"]
MODEL = {"qwen": "qwen2.5:7b", "llama": "llama3.2:3b"}
R = json.load(open("results.json", encoding="utf-8"))
COLOR = {"생각": 35, "계획": 35, "도구 호출": 33, "도구 결과": 36, "답": 32, "채점": 1}

def out(head, text):
    text = " ".join(str(text).split()); pad = " " * (11 - sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in head))
    lab = f"\033[1;{COLOR.get(head, 1)}m{head}\033[0m" if sys.stdout.isatty() else head
    w, line, first = 74, "", True
    for word in text.split(" ") + [None]:
        size = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in line + " " + (word or ""))
        if word is None or size > w:
            print((lab + pad if first else " " * 11) + line); first, line = False, word or ""
        else: line = (line + " " + word).strip()

def short(s, n=170):
    """생각은 길어서 앞부분만 보여 줍니다. 전체는 results.json에 있습니다."""
    s = " ".join(s.split()); return s if len(s) <= n else s[:n] + "…"

def show(conv, mode=""):
    for x in conv:
        if x["role"] == "assistant":
            for c in x.get("tool_calls") or []:
                f = c["function"]; out("도구 호출", f"{f['name']}({', '.join(f'{k}={v!r}' for k, v in f['arguments'].items())})")
            if x.get("content") and x is not conv[-1]: out("계획" if mode == "계획 먼저" else "생각", short(x["content"]))
            elif x.get("content"): out("답", x["content"])
        elif x["role"] == "tool": out("도구 결과", x["content"])

same = lambda a, b: "저장된 기록과 글자까지 같음" if [x.get("content") for x in a] == [x.get("content") for x in b] else "저장된 기록과 다름"
kind, m = A[0], MODEL[A[1]]
if kind in ("심부름", "휴무"):
    mode = A[-1]
    rows = [x for x in R["A1"][m][mode] if x["kind"] == int(A[2])] if kind == "심부름" else R["A2"][m][mode]
    x = rows[int(A[3] if kind == "심부름" else A[2])]; note = ""
    out("부탁", x["q"]); print()
    if LIVE:
        import experiments as X
        t = {k: x[k] for k in ("kind", "seed", "item", "enough", "q")}; new = X.errand(m, t, mode, kind == "휴무"); note = same(new["conv"], x["conv"]); x = new
    show(x["conv"][2:], mode); print()
    out("채점", ("성공" if x["ok"] else "실패: " + x["why"]) + f"  (주문 기록 {x['orders']}, 메시지 {len(x['sent'])}건)")
    if note: print(note)
else:
    if LIVE: import experiments as X; new = X.a3(m, int(A[2]), HOWS)
    for how in HOWS:
        old = x = R["A3"][m][how][int(A[2])]
        if LIVE: x = new[how][0]
        print(f"=== {how} ==="); out("부탁", x["conv"][1]["content"]); show(x["conv"][2:]); out("끝", x["end"])
        if LIVE: print(same(x["conv"], old["conv"]))
        print()
