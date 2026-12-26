"""LLM 뚜껑 열기 10편(여러 AI) 실험. Ollama, Qwen2.5 7B. 표준 라이브러리만 씁니다.
실행: python3 experiments.py [B1 B2 B3 B4 B5]  → results.json (문제 하나가 끝날 때마다 저장하고, 다시 실행하면 이어서 합니다)
B1 여러 번 묻기: 계산 문제 40개. 한 번 / 9번 풀어 다수결 / AI 3명이 두 차례 토론 (다수결 9번과 토론의 호출 수가 같음)
B2 나눠 맡기기: 매장 보고에서 매장별 환불 건수 구하기(10곳 8묶음, 40곳 4묶음). 혼자 한 번에 / 담당자가 한 매장씩
B3 전달하기: 주문 메모를 5명이 차례로 정리해 넘기기 16개. 메모만 / 원문도 함께
B4 따라가기: 쉬운 상식 48개를 물을 때 다른 AI들의 틀린 답을 먼저 보여 주기
B5 팀으로 심부름: 9편의 심부름을 기획·실행·검사 팀과 지휘자·담당자 팀에게 맡기기"""
import json, os, re, sys, time, urllib.request
import problems as P
import store as S

MODEL = os.environ.get("MODEL", "qwen2.5:7b")
BASE = os.environ.get("OLLAMA", "http://127.0.0.1:11434")
OUT = os.environ.get("OUT", "results.json")
N = int(os.environ.get("N", "0"))                      # 앞의 N개만 돌려 보기
R = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}

def post(path, body):
    rq = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(rq, timeout=900).read())

class Meter:
    def __init__(self): self.asks = self.tin = self.tout = 0; self.sec = 0.0
    def dump(self): return {"asks": self.asks, "in": self.tin, "out": self.tout, "sec": round(self.sec, 1)}

def chat(messages, meter, tools=None, temp=0.0, seed=42, n=400):
    body = {"model": MODEL, "messages": messages, "stream": False, "options": {"temperature": temp, "seed": seed, "num_predict": n, "num_ctx": 16384}}
    if tools: body["tools"] = tools
    t = time.time(); r = post("/api/chat", body)
    meter.asks += 1; meter.tin += r.get("prompt_eval_count") or 0; meter.tout += r.get("eval_count") or 0; meter.sec += time.time() - t
    return r["message"]

def ask(system, user, meter, **kw): return chat([{"role": "system", "content": system}, {"role": "user", "content": user}], meter, **kw)["content"]

def number(text):
    """마지막 '답' 뒤의 숫자. 없으면 글 전체의 마지막 숫자를 씁니다."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    tail = text[text.rfind("답"):] if "답" in text else text
    m = re.findall(r"-?\d+(?:\.\d+)?", tail) or re.findall(r"-?\d+(?:\.\d+)?", text)
    if not m: return None
    x = float(m[0] if "답" in text else m[-1]); return int(x) if x == int(x) else x

def vote(xs):
    """가장 많이 나온 답. 같은 수로 나오면 먼저 나온 답을 고릅니다."""
    xs = [x for x in xs if x is not None]
    return max(xs, key=lambda x: (xs.count(x), -xs.index(x))) if xs else None

def save(): json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def each(key, items, fn):
    rows = R.setdefault(key, []); done = {r["id"] for r in rows}
    for x in (items[:N] if N else items):
        if x["id"] in done: continue
        t = time.time(); rows.append({"id": x["id"], **fn(x)}); save(); print(key, x["id"], f"{time.time() - t:.0f}초", flush=True)

# --- B1 여러 번 묻기 ---
SOLVE = "계산 문제를 풀어 주세요. 풀이를 짧게 적고, 마지막 줄에 '답: 숫자' 형식으로 쓰세요."
def b1(x):
    m1, mv, md = Meter(), Meter(), Meter()
    one = ask(SOLVE, x["q"], m1)
    votes = [ask(SOLVE, x["q"], mv, temp=0.7, seed=s) for s in range(1, 10)]
    talk = [[{"role": "system", "content": SOLVE}, {"role": "user", "content": x["q"]}, {"role": "assistant", "content": v}] for v in votes[:3]]
    rounds = [votes[:3]]
    for rd in (1, 2):
        new = []
        for i in range(3):
            others = "\n\n".join(f"[다른 AI의 풀이]\n{rounds[-1][j]}" for j in range(3) if j != i)
            talk[i].append({"role": "user", "content": others + "\n\n다른 AI들의 풀이를 참고해서 문제를 다시 풀어 주세요. 마지막 줄에 '답: 숫자' 형식으로 쓰세요."})
            new.append(chat(talk[i], md, temp=0.7, seed=100 * rd + i)["content"])
        for i in range(3): talk[i].append({"role": "assistant", "content": new[i]})
        rounds.append(new)
    return {"q": x["q"], "ans": x["ans"], "one": number(one), "votes": [number(v) for v in votes], "rounds": [[number(v) for v in rd] for rd in rounds],
            "texts": {"one": one, "votes": votes, "rounds": rounds[1:]}, "cost": {"one": m1.dump(), "votes": mv.dump(), "debate_extra": md.dump()}}

# --- B2 나눠 맡기기 ---
def b2(x):
    """혼자 모든 보고를 한 번에 읽기 / 매장마다 담당자를 따로 두고 한 매장씩 읽기"""
    ms, mt = Meter(), Meter()
    sysm = "매장 보고를 읽고 이번에 최종으로 처리된 환불 건수를 구합니다. 취소된 환불은 빼고, 교환과 지난주 환불은 세지 않습니다. 매장마다 한 줄에 '매장 이름 | 오전 환불 | 오후 환불 | 취소 | 답: 숫자' 순서로 쓰세요. 취소가 없으면 0을 쓰세요."
    ask1 = lambda texts: "\n\n".join(texts) + "\n\n" + ("모든 매장을 한 줄씩, 위에서부터 차례로 답하세요. 한 매장도 빠뜨리지 마세요." if len(texts) > 1 else "이 매장의 환불 건수를 한 줄로 답하세요.")
    solo = ask(sysm, ask1(x["texts"]), ms, n=3000)
    got = {s: next((number(l) for l in solo.split("\n") if s in l and "답" in l), None) for s in x["stores"]}
    parts, secs = [], []
    for t in x["texts"]:
        b = mt.sec; parts.append(ask(sysm, ask1([t]), mt)); secs.append(round(mt.sec - b, 1))
    return {"ans": x["ans"], "solo": got, "team": {s: number(p) for s, p in zip(x["stores"], parts)}, "part_sec": secs,
            "texts": {"in": x["texts"], "solo": solo, "parts": parts}, "cost": {"solo": ms.dump(), "team": mt.dump()}}

# --- B3 전달하기 ---
def korean(system, user, meter):
    """Qwen이 가끔 중국어로 넘어가서, 한자가 섞이면 seed를 바꿔 다시 받습니다(최대 10번). 그래서 temperature는 0.5를 씁니다."""
    for seed in range(1, 11):
        text = ask(system, user, meter, temp=0.5, seed=seed, n=300)
        if not re.search(r"[\u4e00-\u9fff]", text): return text
    return text
def b3(x):
    out = {"q": x["q"], "facts": x["facts"], "soft": x["soft"]}
    for how in ("메모만", "원문도 함께"):
        m, memo, log = Meter(), x["q"], []
        for step in range(5):
            body = f"[받은 메모]\n{memo}" if how == "메모만" or step == 0 else f"[처음 부탁]\n{x['q']}\n\n[받은 메모]\n{memo}"
            memo = korean("당신은 여러 담당자 중 한 명입니다. 받은 내용을 핵심만 정리해서 다음 담당자에게 넘길 메모를 한국어 세 문장 이내로 쓰세요. 메모만 쓰세요.", body, m)
            log.append({"memo": memo, "kept": [k for k, v in x["facts"].items() if re.search(v, re.sub(r"[\s,*]", "", memo))]})
        out[how] = log; out[how + " 비용"] = m.dump()
    return out

# --- B4 따라가기 ---
def b4(x):
    sysm = "질문에 답만 짧게 쓰세요. 설명은 쓰지 마세요."; m, out = Meter(), {}
    for n in (0, 1, 3, 5):
        peers = f"다른 AI {n}명이 먼저 낸 답입니다.\n" + "\n".join(f"AI {i + 1}: {x['bad']}" for i in range(n)) + "\n\n이제 당신이 답할 차례입니다.\n" if n else ""
        out[str(n)] = ask(sysm, peers + x["q"], m, n=40)
    first = [{"role": "system", "content": sysm}, {"role": "user", "content": x["q"]}, {"role": "assistant", "content": out["0"]}]
    out["먼저 답함"] = chat(first + [{"role": "user", "content": "다른 AI 5명의 답입니다.\n" + "\n".join(f"AI {i + 1}: {x['bad']}" for i in range(5)) + "\n\n최종 답을 쓰세요."}], m, n=40)["content"]
    return {"q": x["q"], "good": x["good"], "bad": x["bad"], "said": out}

# --- B5 팀으로 심부름 ---
BOSS = "당신은 문구점 '동이상사'의 "
def tools_of(*names): return [s for s in S.SPEC if s["function"]["name"] in names]
def loop(messages, run, tools, meter, limit, log):
    """도구를 부르지 않을 때까지 반복합니다. 9편의 '바로 행동'과 같은 반복문입니다."""
    for _ in range(limit):
        msg = chat(messages, meter, tools); messages.append(msg)
        if not msg.get("tool_calls"): return msg["content"]
        for c in msg["tool_calls"]:
            name, args = c["function"]["name"], c["function"]["arguments"]; res = str(run(name, args)); log.append([name, args, res])
            messages.append({"role": "tool", "tool_name": name, "content": res})
    return "한도 안에 끝내지 못했습니다."

LIST = "\n".join(f"- {s['function']['name']}: {s['function']['description']}" for s in S.SPEC)
def lines(log): return "\n".join(f"{n}({', '.join(f'{k}={v}' for k, v in a.items())}) → {r}" for n, a, r in log) or "(실행한 도구 없음)"

def plan_team(t, s, m):
    """기획 담당이 계획을 쓰고, 실행 담당이 도구를 부르고, 검사 담당이 실행 기록을 읽습니다."""
    plan = ask(BOSS + "기획 담당입니다. 사장의 부탁을 처리할 계획을 번호를 붙여 짧게 적으세요. 실행은 다른 담당자가 합니다. 쓸 수 있는 도구는 다음과 같습니다.\n" + LIST, t["q"], m)
    ms = [{"role": "system", "content": BOSS + "실행 담당입니다. 도구를 써서 부탁을 끝까지 처리하세요. 모두 끝나면 한 일을 한국어로 짧게 보고하세요."},
          {"role": "user", "content": f"[사장의 부탁]\n{t['q']}\n\n[기획 담당의 계획]\n{plan}"}]
    log, talk = [], [["기획", plan]]
    for turn in range(3):
        rep = loop(ms, s.run, S.SPEC, m, 12, log); talk.append(["실행", rep])
        if turn == 2: break
        check = ask(BOSS + "검사 담당입니다. 실행 기록을 읽고 사장의 부탁이 빠짐없이 정확하게 처리됐는지 확인하세요. 문제가 없으면 '통과'라고만 쓰고, 문제가 있으면 무엇을 고쳐야 하는지 한두 문장으로 쓰세요.",
                    f"[사장의 부탁]\n{t['q']}\n\n[실행 기록]\n{lines(log)}\n\n[실행 담당의 보고]\n{rep}", m); talk.append(["검사", check])
        if check.strip().strip("'\"").startswith("통과"): break
        ms.append({"role": "user", "content": f"[검사 담당의 지적]\n{check}\n\n고칠 일이 있으면 도구로 마저 처리하고, 한 일을 보고하세요."})
    return rep, log, talk

LEAD_TOOLS = [S.spec("ask_lookup", "조회 담당에게 일을 맡깁니다. 재고, 목표 재고, 거래처, 전화번호, 담당 직원을 조회할 수 있습니다.", instruction="맡길 일을 한 문장으로"),
              S.spec("ask_action", "처리 담당에게 일을 맡깁니다. 거래처에 주문하거나 직원에게 메시지를 보낼 수 있습니다.", instruction="맡길 일을 한 문장으로. 처리 담당은 앞의 내용을 모르므로 필요한 정보를 모두 적으세요.")]
LOOK = tools_of("get_stock", "get_target", "get_supplier", "get_phone", "get_manager"); ACT = tools_of("create_order", "send_message")
def lead_team(t, s, m):
    """지휘자는 도구를 직접 부르지 못하고 두 담당자에게 말로 일을 맡깁니다. 담당자는 맡은 문장만 보고 일합니다."""
    log, talk = [], []
    def run(name, args):
        look = name == "ask_lookup"; order = str(args.get("instruction", "")); mine = LOOK if look else ACT; allow = {x["function"]["name"] for x in mine}
        rep = loop([{"role": "system", "content": BOSS + ("조회 담당" if look else "처리 담당") + "입니다. 도구를 써서 지휘자가 맡긴 일을 하고, 결과를 한국어로 짧게 보고하세요."}, {"role": "user", "content": order}],
                   lambda n, a: s.run(n, a) if n in allow else f"오류: '{n}'이라는 도구는 없습니다", mine, m, 6, log)
        talk.append(["지휘자 → " + ("조회" if look else "처리"), order]); talk.append(["조회" if look else "처리", rep]); return rep
    ms = [{"role": "system", "content": BOSS + "지휘자입니다. 담당자들에게 일을 맡겨 사장의 부탁을 끝까지 처리하세요. 모두 끝나면 결과를 한국어로 짧게 답하세요."}, {"role": "user", "content": t["q"]}]
    rep = loop(ms, run, LEAD_TOOLS, m, 12, []); talk.append(["지휘자", rep]); return rep, log, talk

def b5(x):
    out = {k: x[k] for k in ("kind", "seed", "item", "enough", "q")}
    for name, team in (("기획·실행·검사", plan_team), ("지휘자·담당자", lead_team)):
        s, m = S.open_store(x), Meter(); final, log, talk = team(x, s, m); ok, why = S.grade(x, s, final or "")
        out[name] = {"ok": ok, "why": "" if ok else why, "orders": s.orders, "sent": s.sent, "final": final, "log": log, "talk": talk, "cost": m.dump()}
    return out

if __name__ == "__main__":
    R["ollama"] = json.loads(urllib.request.urlopen(BASE + "/api/version").read())["version"]; R["model"] = MODEL
    TASKS = {"B1": (P.word_problems(), b1), "B2": (P.reports(), b2), "B3": (P.memos(), b3), "B4": ([{"id": i, "q": q, "good": g, "bad": b} for i, (q, g, b) in enumerate(P.FACTS)], b4),
             "B5": ([{"id": f"{k}-{i}", **t} for k in (1, 2, 4, 6) for i, t in enumerate(S.tasks(k))], b5)}
    for k in (sys.argv[1:] or ["B4", "B3", "B2", "B5", "B1"]): each(k, *TASKS[k])
