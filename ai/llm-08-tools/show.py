"""results.json에 저장된 실행 기록을 읽기 좋게 보여 줍니다. 모델을 다시 부르지 않습니다.
실행: python show.py 곱셈 | 불필요 | 한문장 | 안내문"""
import json, sys

R = json.load(open("results.json", encoding="utf-8"))
QWEN, LLAMA = "qwen2.5:7b", "llama3.2:3b"
NAME = {QWEN: "Qwen ", LLAMA: "Llama"}

def short(s, n=38):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + "…"

def call(name, args):
    return f"{name}({', '.join(f'{k}={v!r}' for k, v in args.items())})"

def row(x):
    return "도구 호출  " + " / ".join(call(n, a) for n, a in x["calls"]) if x["calls"] else "바로 답함  " + short(x["content"])

def multiply(a=298, b=822):
    """E1: 같은 곱셈을 혼자 풀 때와 계산기가 있을 때"""
    for m in (QWEN, LLAMA):
        x = next(x for x in R["E1"][m] if (x["a"], x["b"]) == (a, b))
        print(f"[{NAME[m].strip()}] {a} × {b} = ?   (정답 {x['ans']})")
        print(f"  혼자 답하기   {short(x['solo'], 52)}")
        for y in x["conv"][1:]:
            for c in y.get("tool_calls") or []: print("  도구 호출     " + call(c["function"]["name"], c["function"]["arguments"]))
            if y["role"] == "tool": print("  도구 결과     " + y["content"])
            elif y["content"]: print("  최종 답       " + short(y["content"], 52))
        print()

def no_need():
    """E3: 도구가 필요 없는 질문 8개"""
    q, l = ([x for x in R["E3"][m]["좋은 이름+설명"] if x["gold"] is None] for m in (QWEN, LLAMA))
    for a, b in zip(q, l):
        print(f"질문: {a['q']}\n  Qwen   {row(a)}\n  Llama  {row(b)}\n")
    print(f"도구를 부른 질문: Qwen {sum(bool(x['calls']) for x in q)}/8, Llama {sum(bool(x['calls']) for x in l)}/8")

def one_sentence():
    """E8: '필요 없으면 부르지 말라'는 문장을 더한 뒤의 Llama"""
    rows = [x for x in R["E8"][LLAMA] if x["gold"] is None]
    print("추가한 문장: 도구가 필요 없는 질문에는 도구를 부르지 말고 바로 답하세요.\n")
    for x in rows: print(f"질문: {x['q']}\n  Llama  {row(x)}")
    print(f"\n도구를 부른 질문: Llama {sum(bool(x['calls']) for x in rows)}/8")

def template():
    """E2: Ollama가 모델마다 붙이는 안내문에서 도구를 소개하는 문장"""
    for m, key in ((QWEN, "You may call"), (LLAMA, "Given the following functions")):
        print(f"[{NAME[m].strip()}]\n" + next(s for s in R["E2"][m]["template"].split("\n") if key in s) + "\n")

if __name__ == "__main__":
    {"곱셈": multiply, "불필요": no_need, "한문장": one_sentence, "안내문": template}[sys.argv[1]]()
