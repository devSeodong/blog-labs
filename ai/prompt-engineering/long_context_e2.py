"""실험 E2: 더 긴 자료 + 모든 문단에 다른 암호(방해 정보). 결과 results_e2.json"""
import json, random, urllib.request, time
MODELS = ["qwen2.5:7b", "llama3.2:3b"]
URL = "http://127.0.0.1:11434/api/chat"
LOG = open("log_e2.txt", "w", encoding="utf-8")
A = "가나다라마바사아자차카타파하솔은초한새누온미별윤도벼시여푸"
B = "람래온루다랑라람오라래랑빛별롱결봄리새르하슬담리나울름"
rr = random.Random(3)
CITIES = []
while len(CITIES) < 60:
    c = rr.choice(A) + rr.choice(B) + rr.choice(B)
    if c not in CITIES: CITIES.append(c)
def chat(model, prompt):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                       "options": {"temperature": 0, "seed": 42, "num_predict": 24, "num_ctx": 16384}}).encode()
    o = json.loads(urllib.request.urlopen(urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}), timeout=900).read())["message"]["content"].strip()
    LOG.write(json.dumps({"m": model, "q": prompt[-120:] if not prompt.startswith("질문") else prompt[:120], "o": o}, ensure_ascii=False) + "\n"); LOG.flush()
    return o
def build(pos, seed, qfirst):
    r = random.Random(seed)
    codes = [r.randint(1000, 9999) for _ in CITIES]
    docs = [(f"[자료 {i+1}] {c}시는 인구 약 {10+i*3}만 명의 도시로, 매년 봄 꽃 축제를 연다. 시청은 도심 북쪽에 있고, 버스 노선은 {12+i}개다. "
             f"{c}시 도서관은 주말에도 문을 열며, 시민 공원에는 산책로가 {2+i%5}km 이어져 있다. {c}시 기록보관소의 출입 암호는 {codes[i]}이다.") for i, c in enumerate(CITIES)]
    idx = {"처음": 1, "가운데": 30, "끝": 58}[pos]
    q = f"질문: {CITIES[idx]}시 기록보관소의 출입 암호는 무엇인가요? 숫자만 답하세요."
    body = "\n".join(docs)
    p = (q + "\n\n<자료>\n" + body + "\n</자료>") if qfirst else ("<자료>\n" + body + "\n</자료>\n\n" + q)
    return p, codes[idx]
R = {"time": time.strftime("%Y-%m-%d %H:%M"), "chars": len(build("처음", 0, False)[0])}
for m in MODELS:
    e = {}; t0 = time.time()
    for qfirst in (False, True):
        for pos in ("처음", "가운데", "끝"):
            ok = 0
            for s in range(8):
                p, code = build(pos, 100 + s, qfirst); ok += str(code) in chat(m, p)
            e[f"{'질문 앞' if qfirst else '질문 뒤'}·{pos}"] = ok / 8
            print(m, pos, qfirst, ok, round(time.time() - t0), flush=True)
    R[m] = e; json.dump(R, open("results_e2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", json.dumps(R, ensure_ascii=False))
