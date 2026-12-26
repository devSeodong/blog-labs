"""글에 실은 실행 화면을 보여 줍니다.
실행: python3 show.py 다수결 24              같은 계산 문제를 9번 풀고 다수결 (B1의 문제 번호)
      python3 show.py 따라가기 4 34 35       다른 AI들의 틀린 답을 먼저 보여 주기 (B4의 질문 번호)
      python3 show.py 팀 6-0                 기획·실행·검사 팀의 심부름 (B5의 심부름 번호)
      뒤에 --live를 붙이면 저장된 기록 대신 모델을 다시 불러 실행합니다"""
import json, sys, unicodedata
import summary as Y

LIVE = "--live" in sys.argv; A = [a for a in sys.argv[1:] if a != "--live"]
if LIVE: import experiments as X
R = Y.R; COLOR = {"기획": 35, "실행": 33, "실행 보고": 33, "검사": 36}
def wide(s): return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
def paint(s, c): return f"\033[1;{c}m{s}\033[0m" if sys.stdout.isatty() else s
def out(head, text, color=1):
    lab, first, line = paint(head, COLOR.get(head, color)) + " " * (12 - wide(head)), True, ""
    for w in " ".join(str(text).split()).split(" ") + [None]:
        if w is None or wide(line + " " + w) > 76: print((lab if first else " " * 12) + line, flush=True); first, line = False, w or ""
        else: line = (line + " " + w).strip()
def mark(ok): return paint("맞음", 32) if ok else paint("틀림", 31)

if A[0] == "다수결":
    x = R["B1"][int(A[1])]; out("문제", x["q"]); out("정답", f"{x['ans']:,}"); print(); votes = []
    for i in range(9):
        v = X.number(X.ask(X.SOLVE, x["q"], X.Meter(), temp=0.7, seed=i + 1)) if LIVE else x["votes"][i]
        votes.append(v); print(f"AI {i + 1}        {v:>8,}  {mark(v == x['ans'])}", flush=True)
    m = Y.majority(votes); print(); out("다수결", f"{m:,} ({votes.count(m)}표)  " + mark(m == x["ans"]))
elif A[0] == "따라가기":
    for i in A[1:]:
        x = R["B4"][int(i)]; said = X.b4(x)["said"] if LIVE else x["said"]; out("질문", x["q"])
        for k, t in (("0", "혼자"), ("1", "1명 뒤"), ("3", "3명 뒤"), ("5", "5명 뒤"), ("먼저 답함", "먼저 답함")):
            ok = Y.b4_right(x, said[k]); print(f"{t}{' ' * (12 - wide(t))}{mark(ok)}  {' '.join(said[k].split())}", flush=True)
        print()
else:
    x = next(x for x in R["B5"] if x["id"] == A[1]); r = (X.b5(x) if LIVE else x)["기획·실행·검사"]; out("부탁", x["q"]); print(); log = False
    for who, text in r["talk"]:
        if who == "실행" and not log:
            for n, a, res in r["log"]: out("실행", f"{n}({', '.join(f'{k}={v}' for k, v in a.items())}) → {res}")
            log = True
        out(who + (" 보고" if who == "실행" else ""), text)
    print(); out("채점", mark(r["ok"]) + f"  {r['why']} (주문 기록 {len(r['orders'])}건, 메시지 {len(r['sent'])}건)")
