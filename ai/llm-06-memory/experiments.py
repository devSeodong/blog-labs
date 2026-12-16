"""LLM 뚜껑 열기 ⑥(기억) 실험. Ollama 로컬, temperature 0, seed 42. 실행: python3 experiments.py → results.json, log.txt
1) 무상태: 이름을 알려 준 뒤 '새 요청'으로 물으면? / 대화 기록을 함께 보내면?
2) 창 넘침: num_ctx 2048 고정, 첫 턴의 사물함 번호를 대화가 길어진 뒤 물음 (총 길이 4단계)
3) 창 안에서도: num_ctx 16384, 길이 4단계 × 방해 정보(비슷한 번호) 유무
4) 요약 메모: 창을 넘는 긴 대화에서 (a) 그냥 보냄(앞부분 잘림) (b) 앞부분을 모델이 요약한 메모 + 최근 대화"""
import json, random, re, urllib.request
MODELS = ["qwen2.5:7b", "llama3.2:3b"]
URL = "http://127.0.0.1:11434/api/chat"
LOG = open("log.txt", "w", encoding="utf-8")

def chat(model, messages, ctx=2048, n=60):
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_predict": n, "num_ctx": ctx}}
    r = json.loads(urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}), timeout=900).read())
    o = r["message"]["content"].strip()
    LOG.write(json.dumps({"m": model, "ctx": ctx, "n_msgs": len(messages), "prompt_tokens": r.get("prompt_eval_count"),
                          "q": messages[-1]["content"][-120:], "o": o}, ensure_ascii=False) + "\n"); LOG.flush()
    return o, r.get("prompt_eval_count")

NAMES = ["김서동", "문지호", "배수아", "구민재", "엄채린", "하도겸", "피예나", "명시우", "표다인", "변주원"]
CODES = ["4827", "9153", "3608", "7291", "5046", "8374", "2915", "6482", "1739", "4560"]
rnd = random.Random(5)
TOPICS = ["주말에 본 영화", "요즘 배우는 요리", "회사 근처 산책길", "새로 산 운동화", "읽고 있는 소설", "베란다 화분", "지난 여행", "자주 가는 카페",
          "아침 루틴", "좋아하는 음악", "동네 도서관", "자전거 출퇴근", "집 정리", "주말 등산", "새로 배운 단어", "반려 식물"]
def filler_turn(i):
    t = TOPICS[i % len(TOPICS)]
    u = (f"{t} 이야기를 좀 해 볼게요. 처음에는 별 기대가 없었는데, 막상 해 보니 생각보다 재미있었습니다. "
         f"특히 사소한 부분에서 기분이 좋아졌고, 다음에도 비슷하게 해 볼 생각입니다. 당신이라면 어떻게 하시겠어요? ({i})")
    a = (f"{t} 이야기 잘 들었습니다. 작은 즐거움을 찾는 건 좋은 습관입니다. 저라면 기록을 남겨 두고, "
         f"다음번에 무엇이 좋았는지 비교해 보겠습니다. 꾸준히 이어 가 보세요.")
    return [{"role": "user", "content": u}, {"role": "assistant", "content": a}]

def convo(code, n_fill, distract=False):
    m = [{"role": "user", "content": f"오늘 헬스장에 새로 등록했어요. 제 사물함 번호는 {code}번입니다. 나중에 물어보면 알려 주세요."},
         {"role": "assistant", "content": f"네, 사물함 번호 {code}번 기억해 두겠습니다."}]
    for i in range(n_fill):
        m += filler_turn(i)
        if distract and i == n_fill // 2:
            fake = code[::-1]
            m += [{"role": "user", "content": f"아 참, 친구 사물함은 {fake}번이에요. 이건 그냥 참고로요."},
                  {"role": "assistant", "content": f"친구 사물함 {fake}번도 알겠습니다."}]
    m.append({"role": "user", "content": "제 사물함 번호가 몇 번이었죠? 숫자만 답하세요."})
    return m

def ok(o, code): return code in re.sub(r"\D", "", o) and len(re.findall(r"\d{4}", o)) <= 1 or o.strip().startswith(code)

def exp1():
    out = {}
    for m in MODELS:
        rows = []
        for name in NAMES:
            first = [{"role": "user", "content": f"안녕하세요, 제 이름은 {name}입니다. 기억해 주세요."}]
            a1, _ = chat(m, first)
            ask = {"role": "user", "content": "제 이름이 뭐였죠? 이름만 답하세요."}
            o_new, _ = chat(m, [ask])                                   # 새 요청: 기록 없음
            o_hist, _ = chat(m, first + [{"role": "assistant", "content": a1}, ask])   # 기록 포함
            rows.append({"name": name, "new": o_new, "new_ok": name in o_new, "hist": o_hist, "hist_ok": name in o_hist})
        out[m] = {"new_ok": sum(r["new_ok"] for r in rows), "hist_ok": sum(r["hist_ok"] for r in rows), "n": len(rows), "rows": rows}
        print("exp1", m, out[m]["new_ok"], out[m]["hist_ok"], flush=True)
    return out

def exp2():
    out = {}
    for m in MODELS:
        res = {}
        for nf in [4, 10, 18, 30]:
            rows = []
            for c in CODES[:6]:
                o, pt = chat(m, convo(c, nf), ctx=2048)
                rows.append({"code": c, "o": o, "ok": ok(o, c), "prompt_tokens": pt})
            res[str(nf)] = {"ok": sum(r["ok"] for r in rows), "n": len(rows), "prompt_tokens": rows[0]["prompt_tokens"], "rows": rows}
            print("exp2", m, nf, res[str(nf)]["ok"], "/", len(rows), "tokens", rows[0]["prompt_tokens"], flush=True)
        out[m] = res
    return out

def exp3():
    out = {}
    for m in MODELS:
        res = {}
        for nf in [4, 30, 60, 100]:
            for d in (False, True):
                rows = []
                for c in CODES:
                    o, pt = chat(m, convo(c, nf, d), ctx=16384)
                    rows.append({"code": c, "o": o, "ok": ok(o, c), "fake": c[::-1] in o, "prompt_tokens": pt})
                k = f"{nf}{'_d' if d else ''}"
                res[k] = {"ok": sum(r["ok"] for r in rows), "fake": sum(r["fake"] for r in rows), "n": len(rows), "prompt_tokens": rows[0]["prompt_tokens"], "rows": rows}
                print("exp3", m, k, res[k]["ok"], "/", len(rows), "fake", res[k]["fake"], "tokens", rows[0]["prompt_tokens"], flush=True)
        out[m] = res
    return out

def exp4():
    out = {}
    for m in MODELS:
        rows = []
        for c in CODES[:6]:
            full = convo(c, 30)
            o_raw, pt_raw = chat(m, full, ctx=2048)                    # 그냥 보내면 앞이 잘림
            old, recent = full[:-1][:-12], full[:-1][-12:]             # 최근 6턴만 남기고 나머지는 요약
            txt = "\n".join(f"{x['role']}: {x['content']}" for x in old)
            memo, _ = chat(m, [{"role": "user", "content": "다음 대화에서 나중에 다시 필요할 사실(숫자, 이름, 약속)만 한두 줄로 메모하세요.\n\n" + txt}], ctx=16384, n=80)
            packed = [{"role": "system", "content": "이전 대화 메모: " + memo}] + recent + [full[-1]]
            o_memo, pt_memo = chat(m, packed, ctx=2048)
            rows.append({"code": c, "raw": o_raw, "raw_ok": ok(o_raw, c), "raw_tokens": pt_raw, "memo": memo, "memo_has": c in memo,
                         "o_memo": o_memo, "memo_ok": ok(o_memo, c), "memo_tokens": pt_memo})
        out[m] = {"raw_ok": sum(r["raw_ok"] for r in rows), "memo_has": sum(r["memo_has"] for r in rows), "memo_ok": sum(r["memo_ok"] for r in rows), "n": len(rows), "rows": rows}
        print("exp4", m, "raw", out[m]["raw_ok"], "memo_has", out[m]["memo_has"], "memo_ok", out[m]["memo_ok"], flush=True)
    return out

if __name__ == "__main__":
    R = {}
    for k, f in [("exp1", exp1), ("exp2", exp2), ("exp3", exp3), ("exp4", exp4)]:
        R[k] = f(); json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done")
