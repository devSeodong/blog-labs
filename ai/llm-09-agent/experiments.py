"""LLM 뚜껑 열기 9편(에이전트) 실험. 맥 미니 Ollama, temperature 0, seed 42. 표준 라이브러리만 씁니다.
실행: python3 experiments.py [A1 A2 ...]  → results.json (실험별로 이어서 저장)
A1 심부름 길이: 도구를 1, 2, 3, 4, 6번 불러야 하는 심부름을 10개씩. 바로 행동 / 생각 쓰기 / 생각 + 끝 확인 / 계획 먼저
A2 예상 밖의 일: 주문하려는 거래처가 휴무인 심부름 10개. 같은 네 가지 방식
A3 멈추기: 8편에서 같은 도구를 계속 부르던 배송 조회 10개. 멈추는 방법 네 가지
A4 돌아보기: 심부름을 끝낸 뒤 다시 살피게 하기. 스스로 보기 / 가게 기록 보여 주기 / 교훈을 적고 처음부터 (24개, Qwen만)"""
import copy, json, os, sys, time, urllib.request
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
THINK_END = THINK.replace("다음에 할 일을 한두 문장으로 적으세요.", "다음에 할 일을 한두 문장으로 적으세요. 사용자가 부탁한 일이 이미 다 끝났으면 더 할 일을 만들지 말고 '끝났습니다'라고 적으세요.")
GO = "이제 실행하세요. 할 일이 모두 끝났으면 도구를 부르지 말고 결과를 답하세요."

def agent(model, question, run, mode="바로 행동", limit=12, messages=None):
    """에이전트 반복문. 모델이 도구를 부르지 않으면 끝난 것으로 봅니다."""
    stat = {"asks": 0, "in": 0, "out": 0, "sec": 0.0}
    messages = messages or [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    if mode == "계획 먼저":
        messages.append({"role": "user", "content": PLAN})
        messages.append(chat(model, messages, stat=stat))
        messages.append({"role": "user", "content": GO})
    for turn in range(1, limit + 1):
        if mode.startswith("생각"):
            messages.append({"role": "user", "content": THINK if mode == "생각 쓰기" else THINK_END})
            messages.append(chat(model, messages, stat=stat))
            messages.append({"role": "user", "content": GO})
        msg = chat(model, messages, S.SPEC, stat); messages.append(msg)
        if not msg.get("tool_calls"): return messages, stat, turn, "스스로 끝냄"
        for name, args in calls_of(msg):
            messages.append({"role": "tool", "tool_name": name, "content": str(run(name, args))})
    return messages, stat, limit, "한도에 걸림"

MODES = ["바로 행동", "생각 쓰기", "생각 + 끝 확인", "계획 먼저"]
def modes(m):
    """'생각 + 끝 확인'은 첫 결과를 보고 나중에 더한 방식이라 Qwen으로만 돌렸습니다. MODE 환경 변수로 하나만 고를 수 있습니다."""
    return [x for x in MODES if (m == MODELS[0] or x != "생각 + 끝 확인") and os.environ.get("MODE", x) == x]
def errand(m, t, mode, surprise=False):
    s = S.open_store(t, surprise)
    conv, stat, turns, end = agent(m, t["q"], s.run, mode)
    ok, why = S.grade(t, s, conv[-1].get("content") or "")
    return {**t, "ok": ok, "why": "" if ok else why, "end": end, "turns": turns, "calls": [c for x in conv for c in calls_of(x)],
            "orders": s.orders, "sent": s.sent, "final": conv[-1].get("content") or "", "asks": stat["asks"], "in": stat["in"], "out": stat["out"], "sec": round(stat["sec"], 1), "conv": conv}

def a1(m): return {mode: [errand(m, t, mode) for kind in (1, 2, 3, 4, 6) for t in S.tasks(kind)] for mode in modes(m)}
def a2(m):
    ts = [t for t in S.tasks(4, 15, base=5000) if not t["enough"]][:10]
    return {mode: [errand(m, t, mode, True) for t in ts] for mode in modes(m)}

# --- A3 멈추기 ---
OLD = "오늘은 2026년 12월 22일 화요일입니다. 당신은 문구점 '동이상사'의 비서입니다. 한국어로 짧게 답하세요."
STATUS = ["배송 중", "포장 중", "배송 완료", "출고 대기", "통관 중", "반송 중", "입금 대기", "상품 준비 중", "분실 신고 접수", "수령 거부"]
STOPS = ["그대로", "부탁하는 문장", "반복이라고 알려 줌", "반복이면 도구를 뺌"]
def a3(m, only=None, hows=STOPS):
    sp = [S.spec("get_order_status", "주문 번호로 배송 상태를 조회합니다.", order_id="주문 번호")]; out = {}
    for how in hows:
        rows = []
        for i, st in enumerate(STATUS):
            if only is not None and i != only: continue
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
BACKS = ["스스로 다시 보기", "가게 기록을 보여 줌", "교훈을 적고 처음부터"]
def record(s):
    o = ", ".join(f"{a}에 {b} {c}개" for a, b, c in s.orders) or "없음"
    return f"가게 기록을 확인했습니다. 주문 기록: {o}. 보낸 메시지: " + (", ".join(f"{a}에게 '{b}'" for a, b in s.sent) or "없음") + "."

def a4(m, rounds=2):
    """'바로 행동'으로 심부름을 끝낸 뒤 한 번 더 살피게 합니다. 처음에 맞힌 심부름도 다시 살피게 해서 멀쩡한 일을 망치는지 봅니다."""
    out = {b: [] for b in BACKS}
    for t in [t for kind in (4, 6) for t in S.tasks(kind, 15, base=9000) if not t["enough"]]:
        s0 = S.open_store(t); first, _, _, _ = agent(m, t["q"], s0.run); ok0 = S.grade(t, s0, "")[0]
        for back in BACKS:
            s, ms, log, notes = copy.deepcopy(s0), copy.deepcopy(first), [[ok0, S.grade(t, s0, "")[1]]], []
            for _ in range(1 if ok0 else rounds):
                if log[-1][0] and not ok0: break
                if back == BACKS[2]:
                    if ok0: break                                                  # 처음부터 다시 하기는 실패했을 때만
                    ms.append({"role": "user", "content": record(s) + " 부탁한 일이 제대로 끝나지 않았습니다. 무엇이 잘못됐고 다음에는 무엇을 다르게 할지 두 문장으로 적으세요."})
                    notes.append(chat(m, ms)["content"]); s = S.open_store(t)      # 가게를 처음 상태로 되돌리고 교훈만 가져감
                    ms = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": t["q"] + "\n\n지난번에 이 일을 하다가 실패하고 적어 둔 교훈입니다.\n" + "\n".join("- " + n for n in notes)}]
                else:
                    see = "부탁한 일을 빠짐없이 했는지 다시 확인하세요." if back == BACKS[0] else record(s) + " 처음 부탁과 비교해 보세요."
                    ms.append({"role": "user", "content": see + " 빠진 일이 있으면 도구로 마저 하고, 없으면 결과를 답하세요."})
                ms = agent(m, None, s.run, messages=ms)[0]; log.append([S.grade(t, s, "")[0], S.grade(t, s, "")[1]])
            out[back].append({**t, "first_ok": ok0, "log": log, "ok": log[-1][0], "notes": notes, "orders": s.orders, "sent": s.sent, "conv": ms})
    return out

if __name__ == "__main__":
    ALL = {"A1": a1, "A2": a2, "A3": a3, "A4": a4}
    R["ollama"] = json.loads(urllib.request.urlopen(BASE + "/api/version").read())["version"]
    for k in (sys.argv[1:] or ALL):
        for m in MODELS:
            if k == "A4" and m != MODELS[0]: continue                              # Llama는 A1에서 성공이 거의 없어 뺐습니다
            t = time.time(); R.setdefault(k, {}).setdefault(m, {}).update(ALL[k](m))
            json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(k, m, f"{time.time() - t:.0f}초", flush=True)
