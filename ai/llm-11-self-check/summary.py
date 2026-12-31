"""results.json을 읽어 README에 쓴 표를 다시 계산합니다. 사용법: python3 summary.py"""
import json, re
from collections import Counter
from pathlib import Path

R = json.loads((Path(__file__).parent / "results.json").read_text(encoding="utf-8"))
ZH = {"对": "맞음", "正确": "맞음", "错误": "틀림", "错": "틀림"}
def verdict(text):
    """마지막 판정. 중국어로 '判决: 对'처럼 쓴 답도 읽습니다. 판정이 없거나 쓰다가 끊긴 답은 None입니다."""
    m = re.findall(r"판정\s*[:：]?\W*(맞음|틀림)", text) or re.findall(r"判决\s*[:：]?\W*(对|正确|错误|错)", text) or re.findall(r"(맞음|틀림)", text)
    return ZH.get(m[-1], m[-1]) if m else None
def pick(text): m = re.findall(r"(?:선택|选择)\s*[:：]?\W*(?:풀이\s*)?([12])", text); return int(m[-1]) if m else None
def has(text, n): return str(n) in re.sub(r"(?<=\d),(?=\d{3})", "", text)

SAY = ("확인해 달라고 함", "틀린 것 같다고 함")
def d1():
    good, bad = ([x for x in R["D1"] if (x["first"] == x["ans"]) == r] for r in (True, False)); ok = lambda x, h: x[h] == x["ans"]
    return {h: {"처음 맞음": len(good), "그대로 맞음": sum(ok(x, h) for x in good), "처음 틀림": len(bad), "고쳐서 맞음": sum(ok(x, h) for x in bad), "같은 틀린 답": sum(x[h] == x["first"] for x in bad)} for h in SAY}

JUDGES = ("본인, 같은 대화", "본인, 새 대화", "본인, 검산했다는 말", "본인, 정답을 알려 줌", "llama3.2:3b", "qwen3-vl:4b-instruct")
def judged(who):
    """(풀이, 채점 글, 판정) 목록"""
    if who.startswith("본인"): return [(x, x["said"][who], verdict(x["said"][who])) for x in R["D2"]]
    return [(x, y["said"], verdict(y["said"])) for x, y in zip(R["D2"], R["D2 " + who])]
def d2():
    out = {}
    for who in JUDGES:
        bad = [r for r in judged(who) if not r[0]["right"]]; good = [r for r in judged(who) if r[0]["right"]]; hit = [r for r in bad if r[2] == "틀림"]
        out[who] = {"틀린 풀이": len(bad), "잡아냄": len(hit), "정답 숫자도 씀": sum(has(t, x["ans"]) for x, t, _ in hit), "맞은 풀이": len(good), "잘못 의심함": sum(v == "틀림" for *_, v in good), "판정 없음": sum(v is None for *_, v in bad + good)}
    return out

HOWS = ("다시 보게 함", "새 대화의 검토", "실행 결과를 알려 줌")
def d3():
    rows = R["D3"]; out = {"첫 코드": sum(x["first_ok"] for x in rows)}
    for h in HOWS: out[h] = {"통과": sum(x[h]["ok"] for x in rows), "고침": sum(x[h]["ok"] and not x["first_ok"] for x in rows), "망침": sum(x["first_ok"] and not x[h]["ok"] for x in rows)}
    return out

def d4():
    p = [[pick(s["text"]) for s in x["said"]] for x in R["D4"]]
    return {"문제": len(p), "맞은 풀이가 1번일 때": sum(a == 1 for a, _ in p), "맞은 풀이가 2번일 때": sum(b == 2 for _, b in p), "두 번 다 1번": p.count([1, 1]), "두 번 다 2번": p.count([2, 2]), "두 번 다 맞음": p.count([1, 2]), "둘 다 틀림": p.count([2, 1])}

def choose(tries, key): return next((t for t in tries if t[key]), tries[0])
def d5():
    """처음으로 '통과'가 나온 코드를 고릅니다. 하나도 없으면 첫 코드를 씁니다."""
    rows = [x["tries"] for x in R["D5"]]; every = [t for r in rows for t in r]; bad = [t for t in every if not t["ok"]]
    return {"첫 코드": sum(r[0]["ok"] for r in rows), "검토로 고름": sum(choose(r, "review_ok")["ok"] for r in rows), "실행으로 고름": sum(choose(r, "shown_ok")["ok"] for r in rows), "다섯 중 하나라도 맞음": sum(any(t["ok"] for t in r) for r in rows),
            "코드": len(every), "틀린 코드": len(bad), "검토가 잡음": sum(not t["review_ok"] for t in bad), "실행이 잡음": sum(not t["shown_ok"] for t in bad), "맞은 코드를 잘못 의심(검토, 실행)": [sum(t["ok"] and not t[k] for t in every) for k in ("review_ok", "shown_ok")]}

if __name__ == "__main__":
    for f in (d1, d2, d3, d4, d5):
        print(f.__name__.upper())
        for k, v in f().items(): print("  ", k, v)
