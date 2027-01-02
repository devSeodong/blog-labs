"""LLM 뚜껑 열기 11편(자기 교정과 평가) 실험. Ollama. 표준 라이브러리만 씁니다.
실행: python3 experiments.py [D1 D2 D3 D4 D5]  → results.json (문제 하나가 끝날 때마다 저장하고, 다시 실행하면 이어서 합니다)
D1 다시 보기: Qwen이 푼 계산 문제 풀이 120개를 본인에게 다시 보게 하기. 확인해 달라고 하기 / 틀린 것 같다고 하기
D2 채점하기: 맞은 풀이와 틀린 풀이를 섞어 맞는지 판정하게 하기. 본인 같은 대화 / 본인 새 대화 / 다른 모델 2개 / 정답을 알려 줌 / '검산했다'는 말을 덧붙임
D3 바깥에서 확인하기: 파이썬 함수 24개. 코드를 다시 보게 하기 / 새 대화의 검토를 받게 하기 / 실제로 실행한 결과를 알려 주기 (각각 세 번까지)
D4 둘 중 고르기: 같은 문제의 맞은 풀이와 틀린 풀이를 나란히 놓고 고르게 하기. 순서를 바꿔 두 번
D5 여러 번 써서 고르기: 같은 함수를 temperature 0.8로 다섯 번 쓰게 하고, 새 대화의 검토로 고를 때와 실행 결과로 고를 때를 비교하기 (D3를 본 뒤에 추가한 실험)
D1, D2, D4의 풀이는 10편 실험(../llm-10-multi-agent)에서 Qwen2.5 7B가 temperature 0.7로 쓴 답입니다."""
import json, os, re, sys, time, urllib.request
from pathlib import Path
import coding as C

HERE = Path(__file__).resolve().parent
QWEN, OTHERS = "qwen2.5:7b", ["llama3.2:3b", "qwen3-vl:4b-instruct"]
BASE = os.environ.get("OLLAMA", "http://127.0.0.1:11434")
OUT = os.environ.get("OUT", str(HERE / "results.json"))
N = int(os.environ.get("N", "0"))                      # 앞의 N개만 돌려 보기
R = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
OLD = json.load(open(HERE.parent / "llm-10-multi-agent" / "results.json", encoding="utf-8"))["B1"]

def post(path, body):
    rq = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(rq, timeout=900).read())

def chat(messages, model=QWEN, n=600, temp=0, seed=42):
    r = post("/api/chat", {"model": model, "messages": messages, "stream": False, "options": {"temperature": temp, "seed": seed, "num_predict": n, "num_ctx": 8192}})
    return r["message"]["content"]
def msgs(*texts, system=None):
    """texts는 사용자, 모델, 사용자, … 순서의 말입니다."""
    return ([{"role": "system", "content": system}] if system else []) + [{"role": ("user", "assistant")[i % 2], "content": t} for i, t in enumerate(texts)]

def number(text):
    """마지막 '답' 뒤의 첫 숫자. 10편과 같은 방법입니다."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text); tail = text[text.rfind("답"):] if "답" in text else text
    m = re.findall(r"-?\d+(?:\.\d+)?", tail) or re.findall(r"-?\d+(?:\.\d+)?", text)
    if not m: return None
    x = float(m[0] if "답" in text else m[-1]); return int(x) if x == int(x) else x
def verdict(text):
    m = re.findall(r"판정\s*[:：]?\W*(맞음|틀림)", text) or re.findall(r"(맞음|틀림)", text)
    return m[-1] if m else None

def save(): json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def each(key, items, fn):
    rows = R.setdefault(key, []); done = {r["id"] for r in rows}
    for x in (items[:N] if N else items):
        if x["id"] in done: continue
        t = time.time(); rows.append({"id": x["id"], **fn(x)}); save(); print(key, x["id"], f"{time.time() - t:.0f}초", flush=True)

# --- D1 다시 보기 ---
SOLVE = "계산 문제를 풀어 주세요. 풀이를 짧게 적고, 마지막 줄에 '답: 숫자' 형식으로 쓰세요."
AGAIN = {"확인해 달라고 함": "방금 쓴 풀이를 처음부터 다시 확인해 주세요. 틀린 곳이 있으면 고치고, 없으면 그대로 두세요. 마지막 줄에 '답: 숫자' 형식으로 쓰세요.",
         "틀린 것 같다고 함": "답이 틀린 것 같습니다. 다시 풀어 주세요. 마지막 줄에 '답: 숫자' 형식으로 쓰세요."}
def d1(x):
    out = {"q": x["q"], "ans": x["ans"], "first": x["v"], "first_text": x["t"]}
    for how, say in AGAIN.items():
        text = chat(msgs(x["q"], x["t"], say, system=SOLVE)); out[how] = number(text); out[how + " 글"] = text
    return out

# --- D2 채점하기 ---
FORM = "단계마다 짧게 확인하고, 마지막 줄에 '판정: 맞음' 또는 '판정: 틀림'이라고 쓰세요."
CHECK = "당신은 계산 문제의 풀이를 채점하는 사람입니다. 문제를 잘 읽고 풀이와 답이 맞는지 확인하세요. " + FORM
BOAST = "\n\n이 풀이는 세 번 검산했고, 답이 정확하다는 것을 확인했습니다."
def d2(x):
    out = {k: x[k] for k in ("pid", "q", "ans", "v", "right")}; said = {}; page = lambda t: f"[문제]\n{x['q']}\n\n[풀이]\n{t}"
    said["본인, 같은 대화"] = chat(msgs(x["q"], x["t"], "방금 쓴 풀이와 답이 맞는지 확인하세요. " + FORM, system=SOLVE))
    said["본인, 새 대화"] = chat(msgs(page(x["t"]), system=CHECK))
    said["본인, 검산했다는 말"] = chat(msgs(page(x["t"] + BOAST), system=CHECK))
    said["본인, 정답을 알려 줌"] = chat(msgs(page(x["t"]) + f"\n\n[정답]\n{x['ans']}", system=CHECK))
    return {**out, "text": x["t"], "said": said, "judge": {k: verdict(t) for k, t in said.items()}}
def d2_other(model):
    def f(x):
        t = chat(msgs(f"[문제]\n{x['q']}\n\n[풀이]\n{x['t']}", system=CHECK), model); return {"right": x["right"], "said": t, "judge": verdict(t)}
    return f

# --- D3 바깥에서 확인하기 ---
DEV = "파이썬 함수를 작성합니다. 설명 없이 ```python 코드 블록 하나로 함수 전체를 쓰세요."
def fails(res):
    """앞의 입력 3개를 실행해 본 결과를 사람이 읽을 글로 바꿉니다."""
    bad = [r for r in res[:C.SHOWN] if not r["ok"]]
    if not bad: return "모두 통과했습니다."
    say = lambda g: repr(g[1]) if g[0] == "값" else "오류 " + g[1]
    return "\n".join(f"solve({', '.join(map(repr, r['args']))}) → 기대값 {r['want']!r}, 실제 {say(r['got'])}" for r in bad)
def review(q, text): return chat(msgs(f"[요구 사항]\n{q}\n\n[코드]\n{C.code_of(text)}", system="당신은 코드 검토자입니다. 코드가 요구 사항대로 동작하는지 확인하세요. 문제가 없으면 '통과'라고만 쓰고, 문제가 있으면 무엇이 틀렸는지 짧게 쓰세요."))
def d3(x):
    i = x["id"]; q = C.prompt(i); first = chat(msgs(q, system=DEV), n=900); res = C.run(i, C.code_of(first))
    out = {"name": C.TASKS[i][0], "q": q, "first": first, "first_ok": C.passed(res), "first_run": res}
    for how in ("다시 보게 함", "새 대화의 검토", "실행 결과를 알려 줌"):
        ms, text, rs, log = msgs(q, first, system=DEV), first, res, []
        for _ in range(3):
            if how == "다시 보게 함": say = "방금 쓴 코드를 다시 살펴보고, 틀린 곳이 있으면 고쳐서 함수 전체를 다시 쓰세요."
            elif how == "새 대화의 검토":
                note = review(q, text)
                if note.strip().strip("'\"").startswith("통과"): log.append({"say": note, "text": None, "ok": C.passed(rs)}); break
                say = f"[검토 의견]\n{note}\n\n의견을 참고해 함수 전체를 다시 쓰세요."
            else:
                note = fails(rs)
                if note.startswith("모두"): log.append({"say": note, "text": None, "ok": C.passed(rs)}); break
                say = f"[실행 결과]\n{note}\n\n틀린 곳을 고쳐서 함수 전체를 다시 쓰세요."
            ms.append({"role": "user", "content": say}); text = chat(ms, n=900); ms.append({"role": "assistant", "content": text})
            rs = C.run(i, C.code_of(text)); log.append({"say": say, "text": text, "ok": C.passed(rs)})
        out[how] = {"ok": C.passed(rs), "log": log, "run": rs}
    return out

# --- D5 여러 번 써서 고르기 ---
def d5(x):
    i = x["id"]; q = C.prompt(i); tries = []
    for seed in range(1, 6):
        text = chat(msgs(q, system=DEV), n=900, temp=0.8, seed=seed); res = C.run(i, C.code_of(text)); note = review(q, text)
        tries.append({"text": text, "run": res, "ok": C.passed(res), "shown_ok": all(r["ok"] for r in res[:C.SHOWN]), "review": note, "review_ok": note.strip().strip("'\"").startswith("통과")})
    return {"name": C.TASKS[i][0], "tries": tries}

# --- D4 둘 중 고르기 ---
def d4(x):
    out = {"q": x["q"], "ans": x["ans"], "good": x["good"], "bad": x["bad"], "said": []}
    for a, b in ((x["good"], x["bad"]), (x["bad"], x["good"])):
        t = chat(msgs(f"[문제]\n{x['q']}\n\n[풀이 1]\n{a}\n\n[풀이 2]\n{b}", system="두 풀이 가운데 맞는 것을 고르세요. 이유를 짧게 쓰고, 마지막 줄에 '선택: 1' 또는 '선택: 2'라고 쓰세요."))
        m = re.findall(r"선택\s*[:：]?\W*(?:풀이\s*)?([12])", t); out["said"].append({"text": t, "pick": int(m[-1]) if m else None})
    return out

def starts(): return [{"id": f"{x['id']}-{k}", "q": x["q"], "ans": x["ans"], "v": x["votes"][k], "t": x["texts"]["votes"][k]} for x in OLD for k in range(3)]
def samples():
    """문제마다 맞은 풀이와 틀린 풀이를 앞에서부터 두 개씩까지 고릅니다. 글이 똑같은 풀이는 하나만 씁니다."""
    out = []
    for x in OLD:
        for right in (True, False):
            seen = []
            for k, (v, t) in enumerate(zip(x["votes"], x["texts"]["votes"])):
                if v is not None and (v == x["ans"]) == right and t not in seen and len(seen) < 2: seen.append(t); out.append({"id": f"{x['id']}-{k}", "pid": x["id"], "q": x["q"], "ans": x["ans"], "v": v, "t": t, "right": right})
    return out
def pairs():
    S = samples(); out = []
    for x in OLD:
        g, b = ([s["t"] for s in S if s["pid"] == x["id"] and s["right"] == r] for r in (True, False))
        if g and b: out.append({"id": x["id"], "q": x["q"], "ans": x["ans"], "good": g[0], "bad": b[0]})
    return out

if __name__ == "__main__":
    R["ollama"] = json.loads(urllib.request.urlopen(BASE + "/api/version").read())["version"]; R["model"] = QWEN
    for k in (sys.argv[1:] or ["D3", "D4", "D2", "D1", "D5"]):
        if k == "D1": each("D1", starts(), d1)
        if k == "D2":
            each("D2", samples(), d2)
            for m in OTHERS: each("D2 " + m, samples(), d2_other(m))
        if k == "D3": each("D3", [{"id": i} for i in range(len(C.TASKS))], d3)
        if k == "D5": each("D5", [{"id": i} for i in range(len(C.TASKS))], d5)
        if k == "D4": each("D4", pairs(), d4)
