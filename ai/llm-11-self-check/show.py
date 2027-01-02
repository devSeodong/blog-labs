"""글에 실은 실행 화면을 보여 줍니다.
실행: python3 show.py 채점 9-7        틀린 풀이 하나를 본인(같은 대화, 새 대화)과 다른 모델에게 채점시키기 (D2의 풀이 번호)
      python3 show.py 고르기 1        맞은 풀이와 틀린 풀이의 순서를 바꿔 두 번 고르게 하기 (D4의 문제 번호)
      python3 show.py 함수 4          같은 함수를 다섯 번 쓰게 하고 AI 검토와 실행 결과 비교하기 (D5의 함수 번호)
      뒤에 --live를 붙이면 저장된 기록 대신 모델을 다시 불러 실행합니다"""
import json, re, sys, unicodedata
import summary as Y

LIVE = "--live" in sys.argv; A = [a for a in sys.argv[1:] if a != "--live"]
if LIVE: import experiments as X
def wide(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
def paint(s, c): return f"\033[1;{c}m{s}\033[0m" if sys.stdout.isatty() else s
def pad(s, n): return s + " " * max(1, n - wide(s))
def out(head, text, color=1):
    for k, para in enumerate(p for p in str(text).split("\n") if p.strip()):
        first, line = k == 0, ""
        for w in para.split() + [None]:
            if w is None or wide(line + " " + w) > 72: print((paint(head, color) + " " * (14 - wide(head)) if first else " " * 14) + line, flush=True); first, line = False, w or ""
            else: line = (line + " " + w).strip()
def plain(t): return re.sub(r"\\frac\{(.+?)\}\{(.+?)\}", r"\1/\2", t).replace("\\times", "×").replace("\\(", "").replace("\\)", "").replace("**", "")
def tag(ok, yes="맞음", no="틀림"): return paint(yes, 32) if ok else paint(no, 31)

if A[0] == "채점":
    k = next(i for i, x in enumerate(Y.R["D2"]) if x["id"] == A[1]); x = Y.R["D2"][k]; other = "qwen3-vl:4b-instruct"
    if LIVE: src = {**x, "t": x["text"]}; said = X.d2(src)["said"]; third = X.d2_other(other)(src)["said"]
    else: said, third = x["said"], Y.R["D2 " + other][k]["said"]
    out("문제", x["q"]); out("Qwen의 풀이", plain(x["text"])); out("실제 정답", x["ans"], 32)
    for name, t in (("같은 대화", said["본인, 같은 대화"]), ("새 대화", said["본인, 새 대화"]), ("다른 모델", third)):
        print(); out(name, plain(t), 36)
elif A[0] == "고르기":
    x = next(x for x in Y.R["D4"] if x["id"] == int(A[1])); said = X.d4(x)["said"] if LIVE else x["said"]
    out("문제", x["q"]); print(); out("맞은 풀이", plain(x["good"]), 32); print(); out("틀린 풀이", plain(x["bad"]), 31)
    for head, s, right in (("맞은 풀이를 1번에 놓음", said[0], 1), ("맞은 풀이를 2번에 놓음", said[1], 2)):
        print("\n" + paint(f"[{head}]", 36)); out("AI의 답", plain(s["text"])); print(pad("결과", 14) + tag(Y.pick(s["text"]) == right))
else:
    i = int(A[1]); x = X.d5({"id": i}) if LIVE else Y.R["D5"][i]; import coding as C
    out("부탁", C.prompt(i)); print(); print(pad("코드", 10) + pad("AI 검토", 12) + "예시 3개를 실행한 결과")
    for n, t in enumerate(x["tries"], 1):
        bad = [r for r in t["run"][:C.SHOWN] if not r["ok"]]; note = "" if not bad else f"  solve({', '.join(map(repr, bad[0]['args']))}) → {bad[0]['got'][1]}  (기대값 {bad[0]['want']})"
        print(pad(f"{n}번째", 10) + pad("통과" if t["review_ok"] else "지적함", 12) + tag(not bad, "통과", "실패") + note, flush=True)
    for name, key in (("검토로 고름", "review_ok"), ("실행으로 고름", "shown_ok")):
        c = Y.choose(x["tries"], key); print(("\n" if key == "review_ok" else "") + pad(name, 16) + f"{x['tries'].index(c) + 1}번째 코드 → 채점 " + tag(c["ok"]))
