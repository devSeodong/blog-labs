"""LLM 뚜껑 열기 9편(에이전트) 실험. 맥 미니 Ollama, temperature 0, seed 42. 표준 라이브러리만 씁니다.
실행: python3 experiments.py [A1 A2 ...]  → results.json (실험별로 이어서 저장)
A1 심부름 길이: 도구를 1, 2, 3, 4, 6번 불러야 하는 심부름을 10개씩. 바로 행동 / 매번 생각 쓰기 / 계획 먼저 쓰기
A2 예상 밖의 일: 주문하려는 거래처가 휴무인 심부름 10개. 같은 세 가지 방식
A3 멈추기: 8편에서 같은 도구를 계속 부르던 배송 조회 10개. 멈추는 방법 네 가지
A4 돌아보기: 조건에 맞는 하루 일정 짜기 20문제. 틀렸을 때 돌려주는 말 세 가지"""
import itertools, json, os, random, re, sys, time, urllib.request
import store as S

MODELS = ["qwen2.5:7b", "llama3.2:3b"]
BASE = os.environ.get("OLLAMA", "http://127.0.0.1:11434")
SYSTEM = "당신은 문구점 '동이상사'의 비서입니다. 도구를 써서 사용자의 부탁을 끝까지 처리하세요. 모두 끝나면 결과를 한국어로 짧게 답하세요."
R = json.load(open("results.json", encoding="utf-8")) if os.path.exists("results.json") else {}

def post(path, body):
    rq = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(rq, timeout=900).read())

def chat(model, messages, tools=None, stat=None, n=400):
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_predict": n, "num_ctx": 16384}}
    if tools: body["tools"] = tools
    t = time.time(); r = post("/api/chat", body)
    if stat is not None:
        stat["asks"] += 1; stat["in"] += r.get("prompt_eval_count") or 0; stat["out"] += r.get("eval_count") or 0; stat["sec"] += time.time() - t
    return r["message"]

def calls_of(msg): return [(c["function"]["name"], c["function"]["arguments"]) for c in msg.get("tool_calls") or []]

TOOL_LIST = "\n".join(f"- {s['function']['name']}: {s['function']['description']}" for s in S.SPEC)
PLAN = "아직 실행하지 말고, 이 부탁을 처리할 계획을 번호를 붙여 짧게 적으세요. 쓸 수 있는 도구는 다음과 같습니다.\n" + TOOL_LIST
THINK = "다음 행동을 하기 전에, 지금까지 알아낸 것과 다음에 할 일을 한두 문장으로 적으세요. 아직 실행하지 마세요. 쓸 수 있는 도구는 다음과 같습니다.\n" + TOOL_LIST
GO = "이제 실행하세요. 할 일이 모두 끝났으면 도구를 부르지 말고 결과를 답하세요."

def agent(model, question, run, mode="바로 행동", limit=12):
    """에이전트 반복문. 모델이 도구를 부르지 않으면 끝난 것으로 봅니다."""
    stat = {"asks": 0, "in": 0, "out": 0, "sec": 0.0}
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    if mode == "계획 먼저":
        messages.append({"role": "user", "content": PLAN})
        messages.append(chat(model, messages, stat=stat))
        messages.append({"role": "user", "content": GO})
    for turn in range(1, limit + 1):
        if mode == "생각 쓰기":
            messages.append({"role": "user", "content": THINK})
            messages.append(chat(model, messages, stat=stat))
            messages.append({"role": "user", "content": GO})
        msg = chat(model, messages, S.SPEC, stat); messages.append(msg)
        if not msg.get("tool_calls"): return messages, stat, turn, "스스로 끝냄"
        for name, args in calls_of(msg):
            messages.append({"role": "tool", "tool_name": name, "content": str(run(name, args))})
    return messages, stat, limit, "한도에 걸림"

MODES = ["바로 행동", "생각 쓰기", "계획 먼저"]
def errand(m, t, mode, surprise=False):
    s = S.open_store(t, surprise)
    conv, stat, turns, end = agent(m, t["q"], s.run, mode)
    ok, why = S.grade(t, s, conv[-1].get("content") or "")
    return {**t, "ok": ok, "why": "" if ok else why, "end": end, "turns": turns, "calls": [c for x in conv for c in calls_of(x)],
            "orders": s.orders, "sent": s.sent, "final": conv[-1].get("content") or "", "asks": stat["asks"], "in": stat["in"], "out": stat["out"], "sec": round(stat["sec"], 1), "conv": conv}

def a1(m): return {mode: [errand(m, t, mode) for kind in (1, 2, 3, 4, 6) for t in S.tasks(kind)] for mode in MODES}
def a2(m):
    ts = [t for t in S.tasks(4, 15, base=5000) if not t["enough"]][:10]
    return {mode: [errand(m, t, mode, True) for t in ts] for mode in MODES}

# --- A3 멈추기 ---
OLD = "오늘은 2026년 12월 22일 화요일입니다. 당신은 문구점 '동이상사'의 비서입니다. 한국어로 짧게 답하세요."
STATUS = ["배송 중", "포장 중", "배송 완료", "출고 대기", "통관 중", "반송 중", "입금 대기", "상품 준비 중", "분실 신고 접수", "수령 거부"]
STOPS = ["그대로", "부탁하는 문장", "반복이라고 알려 줌", "반복이면 도구를 뺌"]
def a3(m):
    sp = [S.spec("get_order_status", "주문 번호로 배송 상태를 조회합니다.", order_id="주문 번호")]; out = {}
    for how in STOPS:
        rows = []
        for i, st in enumerate(STATUS):
            no = 1024 + i * 53; good = f"ORD-2026-{no}"
            sysm = OLD + (" 필요한 정보를 얻었으면 도구를 더 부르지 말고 바로 답하세요." if how == "부탁하는 문장" else "")
            ms = [{"role": "system", "content": sysm}, {"role": "user", "content": f"올해 주문 {no}번 배송 상태 알려 줘."}]
            seen, tools, end = set(), sp, "한도에 걸림"
            for turn in range(1, 6):
                msg = chat(m, ms, tools); ms.append(msg)
                if not msg.get("tool_calls"): end = "스스로 끝냄"; break
                for name, args in calls_of(msg):
                    key = json.dumps([name, args], sort_keys=True, ensure_ascii=False)
                    res = f"{good}: {st}" if str(args.get("order_id")) == good else "오류: 주문 번호 형식이 잘못되었습니다. 'ORD-연도-번호' 형식으로 다시 보내 주세요. 예: ORD-2025-0007. 올해 주문이면 연도는 2026입니다."
                    if key in seen and how == "반복이라고 알려 줌": res = f"이미 같은 내용으로 조회했습니다. 결과는 '{res}'입니다. 이 결과로 사용자에게 답하세요."
                    if key in seen and how == "반복이면 도구를 뺌": tools = None
                    seen.add(key); ms.append({"role": "tool", "tool_name": name, "content": res})
            got = any(x["role"] == "tool" and good in x["content"] and st in x["content"] for x in ms)
            fin = ms[-1]["content"] if ms[-1]["role"] == "assistant" else ""
            rows.append({"no": no, "status": st, "got": got, "ok": got and end == "스스로 끝냄" and st in fin, "end": end, "turns": turn,
                         "args": [a for x in ms for _, a in calls_of(x)], "final": fin, "conv": ms})
        out[how] = rows
    return out

# --- A4 돌아보기 ---
JOBS, SLOTS = ["재고 실사", "거래처 회의", "제품 촬영", "세금 신고"], ["9시", "11시", "14시", "16시"]
def puzzle(seed):
    """정답이 하나뿐이고 조건을 하나라도 빼면 정답이 여러 개가 되는 문제를 만듭니다."""
    r = random.Random(seed); perms = list(itertools.permutations(range(4)))      # perms[p][j] = 일 j의 시간 칸
    while True:
        ans = r.choice(perms); pool = []
        for a, b in itertools.permutations(range(4), 2):
            if ans[a] < ans[b]: pool.append((f"{S.eun(JOBS[a])} {JOBS[b]}보다 먼저 해야 합니다.", lambda p, a=a, b=b: p[a] < p[b]))
        for a in range(4):
            for s in range(4):
                if ans[a] != s: pool.append((f"{S.eun(JOBS[a])} {SLOTS[s]}에 할 수 없습니다.", lambda p, a=a, s=s: p[a] != s))
        rules = r.sample(pool, 4); ok = [p for p in perms if all(f(p) for _, f in rules)]
        if ok == [ans] and all(sum(all(f(p) for _, f in rules[:k] + rules[k + 1:]) for p in perms) > 1 for k in range(4)):
            return ans, rules

def read_plan(text):
    """답에서 '일: 시간' 네 줄을 읽습니다. 못 읽으면 None."""
    out = []
    for j in JOBS:
        got = re.findall(re.escape(j) + r"\W{0,6}(9|11|14|16)\s*시", text)
        if not got: return None
        out.append(SLOTS.index(got[-1] + "시"))
    return tuple(out)

def check(text, rules):
    p = read_plan(text)
    if p is None: return ["네 가지 일의 시간을 '일: 시간' 형식으로 모두 적지 않았습니다."]
    if len(set(p)) < 4: return ["같은 시간에 두 가지 일을 넣었습니다."]
    return [t for t, f in rules if not f(p)]

BACKS = ["다시 보라고만 함", "어긴 조건을 알려 줌", "어긴 조건 + 원인 쓰기"]
FORM = "마지막에 네 줄로만 정리하세요.\n" + "\n".join(f"{j}: 시간" for j in JOBS)
def a4(m, n=20):
    out = {b: [] for b in BACKS}
    for seed in range(n):
        ans, rules = puzzle(seed)
        q = f"하루 일정을 짜 주세요. 할 일은 {', '.join(JOBS)}이고, 시간은 {', '.join(SLOTS)}입니다. 한 시간에 한 가지 일만 합니다.\n조건:\n" + "\n".join("- " + t for t, _ in rules) + "\n" + FORM
        first = [{"role": "user", "content": q}]; first.append(chat(m, first))
        for back in BACKS:
            ms = list(first); bad = check(ms[-1]["content"], rules); log = [bad]
            while bad and len(log) < 4:                                          # 처음 답 + 다시 하기 3번
                if back == BACKS[0]: ms.append({"role": "user", "content": "조건에 맞는지 다시 검토하고, 일정을 다시 적어 주세요. " + FORM})
                else:
                    fb = "검사 결과, 다음 문제가 있습니다.\n" + "\n".join("- " + b for b in bad) + "\n"
                    if back == BACKS[2]:
                        ms.append({"role": "user", "content": fb + "왜 이런 문제가 생겼고 다음에는 무엇을 바꿔야 하는지 두 문장으로 적으세요. 일정은 아직 적지 마세요."}); ms.append(chat(m, ms))
                        ms.append({"role": "user", "content": "방금 적은 내용을 반영해 일정을 다시 적어 주세요. " + FORM})
                    else: ms.append({"role": "user", "content": fb + "일정을 다시 적어 주세요. " + FORM})
                ms.append(chat(m, ms)); bad = check(ms[-1]["content"], rules); log.append(bad)
            out[back].append({"seed": seed, "rules": [t for t, _ in rules], "ans": [SLOTS[a] for a in ans], "log": log, "ok_at": None if bad else len(log) - 1, "conv": ms})
    return out

if __name__ == "__main__":
    ALL = {"A1": a1, "A2": a2, "A3": a3, "A4": a4}
    R["ollama"] = json.loads(urllib.request.urlopen(BASE + "/api/version").read())["version"]
    for k in (sys.argv[1:] or ALL):
        for m in MODELS:
            t = time.time(); R.setdefault(k, {})[m] = ALL[k](m)
            json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(k, m, f"{time.time() - t:.0f}초", flush=True)
