"""LLM 뚜껑 열기 7편(RAG·임베딩) 실험. 맥 미니 Ollama, temperature 0, seed 42.
실행: python3 experiments.py  → results.json, log.txt
E1 키워드(BM25, 글자 2개 단위) vs 임베딩(bge-m3, nomic-embed-text) vs 하이브리드(RRF) 검색
E2 문장 코사인 유사도 행렬 + PCA 2차원 좌표 (그림용)
E3 같은 문장, 다른 임베딩 모델 (차원, 순위 차이)
E4 RAG 적용 전후 답변 (qwen2.5:7b, llama3.2:3b)
E5 청크 크기 바꾸기 (검색 적중, 답변 정확도)
E6 리랭킹 (임베딩 상위 10개를 LLM이 다시 점수 매김)
E7 틀린 자료를 주면 (가상 규정 / 상식과 어긋나는 자료)"""
import json, math, re, subprocess, urllib.request, urllib.error, collections
import numpy as np
from corpus import SECTIONS, QUERIES
LLMS = ["qwen2.5:7b", "llama3.2:3b"]
EMBS = ["bge-m3", "nomic-embed-text"]
BASE = "http://127.0.0.1:11434"
LOG = open("log.txt", "w", encoding="utf-8")
R = {}

def post(path, body):
    return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}), timeout=900).read())

def embed(model, texts):
    v = np.array(post("/api/embed", {"model": model, "input": texts})["embeddings"], dtype=np.float64)
    return v / np.linalg.norm(v, axis=1, keepdims=True)

def chat(model, prompt, n=200):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_predict": n, "num_ctx": 8192}}
    try:
        o = post("/api/chat", body)["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        # [수정] Ollama 0.40은 같은 토큰 반복 시 500("token repeat limit reached")으로 중단함.
        # 같은 요청을 stream으로 다시 보내 중단 전까지 생성된 텍스트를 받고 표시를 붙임.
        err = e.read().decode(errors="replace"); body["stream"] = True; parts = []
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + "/api/chat", data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json"}), timeout=900) as resp:
                for line in resp:
                    if not line.strip(): continue
                    j = json.loads(line)
                    if "error" in j: err = j["error"]; break
                    parts.append(j.get("message", {}).get("content", ""))
        except urllib.error.HTTPError as e2: err = e2.read().decode(errors="replace")
        o = "".join(parts).strip() + f" [중단: {err}]"
    LOG.write(json.dumps({"m": model, "q": prompt[-200:], "o": o}, ensure_ascii=False) + "\n"); LOG.flush()
    return o

for m in EMBS + LLMS:
    subprocess.run(["ollama", "pull", m], check=False)

DOCS = [f"제{n}조 ({t}) {x}" for n, t, x in SECTIONS]
IDS = [n for n, _, _ in SECTIONS]

# ---------- 키워드 검색: 공백·문장부호 제거 후 글자 2개씩 자른 BM25 ----------
def grams(s):
    s = re.sub(r"[^\w]", " ", s)
    out = []
    for w in s.split():
        out += [w[i:i+2] for i in range(len(w) - 1)] if len(w) > 1 else [w]
    return out
class BM25:
    def __init__(s, docs, k1=1.5, b=0.75):
        s.d = [collections.Counter(grams(x)) for x in docs]; s.L = [sum(c.values()) for c in s.d]
        s.avg = sum(s.L) / len(s.L); s.N = len(docs); s.k1, s.b = k1, b
        s.df = collections.Counter(g for c in s.d for g in c)
    def scores(s, q):
        out = []
        for c, L in zip(s.d, s.L):
            t = 0.0
            for g in grams(q):
                if g in c:
                    idf = math.log(1 + (s.N - s.df[g] + .5) / (s.df[g] + .5))
                    t += idf * c[g] * (s.k1 + 1) / (c[g] + s.k1 * (1 - s.b + s.b * L / s.avg))
            out.append(t)
        return np.array(out)

def rank_of(scores, gold_idx):
    order = list(np.argsort(-scores)); return order.index(gold_idx) + 1, order

def rrf(*orders, k=60):
    sc = collections.defaultdict(float)
    for o in orders:
        for r, i in enumerate(o): sc[i] += 1 / (k + r + 1)
    return np.array([sc[i] for i in range(len(DOCS))])

# ---------- E1 ----------
bm = BM25(DOCS)
DV = {m: embed(m, DOCS) for m in EMBS}
# nomic-embed-text는 검색용 접두어를 권장하므로 그대로 따름
def qvec(m, q): return embed(m, [("search_query: " + q) if m == "nomic-embed-text" else q])[0]
DV["nomic-embed-text"] = embed("nomic-embed-text", ["search_document: " + d for d in DOCS])
rows = []
for q, gold, ans, kind in QUERIES:
    gi = IDS.index(gold); row = {"q": q, "gold": gold, "kind": kind}
    s_bm = bm.scores(q); row["bm25"], o_bm = rank_of(s_bm, gi); row["bm25_top"] = IDS[o_bm[0]]
    for m in EMBS:
        s = DV[m] @ qvec(m, q); row[m], o = rank_of(s, gi); row[m + "_top"] = IDS[o[0]]
        row[m + "_cos_gold"] = round(float(s[gi]), 3); row[m + "_cos_top"] = round(float(s[o[0]]), 3)
        if m == "bge-m3": o_e = o
    row["hybrid"], _ = rank_of(rrf(o_bm, o_e), gi)
    rows.append(row); print("E1", row, flush=True)
summ = {}
for key in ["bm25", "bge-m3", "nomic-embed-text", "hybrid"]:
    summ[key] = {"hit1": sum(r[key] == 1 for r in rows), "hit3": sum(r[key] <= 3 for r in rows), "n": len(rows)}
R["E1"] = {"summary": summ, "rows": rows}; print("E1 summary", summ, flush=True)

# ---------- E2 ----------
S2 = ["회사를 그만두고 싶다.", "퇴사 절차를 안내해 주세요.", "사직서를 제출하는 방법", "우리 회사는 역사가 깊습니다.",
      "점심 메뉴 추천해 줘.", "오늘 저녁 뭐 먹지?", "강아지가 공원에서 뛰어논다.", "개 한 마리가 잔디밭을 달린다."]
e2 = {"sentences": S2}
for m in EMBS:
    V = embed(m, S2); C = V @ V.T
    X = V - V.mean(0); U, Sg, Wt = np.linalg.svd(X, full_matrices=False); P = X @ Wt[:2].T
    e2[m] = {"dim": int(V.shape[1]), "cos": np.round(C, 3).tolist(), "pca2": np.round(P, 4).tolist(),
             "pca_var": np.round(Sg[:2] ** 2 / (Sg ** 2).sum(), 3).tolist(),
             "euclid_0": np.round(np.linalg.norm(V - V[0], axis=1), 3).tolist(), "first8": np.round(V[0][:8], 4).tolist()}
# 글자 겹침(자카드) 비교용
def jac(a, b): A, B = set(grams(a)), set(grams(b)); return round(len(A & B) / max(1, len(A | B)), 3)
e2["jaccard_0"] = [jac(S2[0], s) for s in S2]
R["E2"] = e2; print("E2", e2["bge-m3"]["cos"][0], e2["jaccard_0"], flush=True)

# ---------- E3: 같은 문장, 다른 모델 ----------
same = "회사를 그만두고 싶다."
e3 = {m: {"dim": int(embed(m, [same]).shape[1]), "first5": np.round(embed(m, [same])[0][:5], 4).tolist()} for m in EMBS}
R["E3"] = e3

# ---------- E4: RAG 전후 ----------
def retrieve(q, k=3, docs=DOCS, V=None):
    V = DV["bge-m3"] if V is None else V
    s = V @ qvec("bge-m3", q); o = np.argsort(-s)[:k]; return [docs[i] for i in o]
P_NO = "다음 질문에 한국어로 짧게 답하세요. 회사 이름은 동이상사입니다.\n질문: {q}"
P_RAG = ("아래 [자료]는 동이상사 업무 매뉴얼에서 찾은 조항입니다. 자료에 근거해 한국어로 짧게 답하고, 근거 조항 번호를 함께 쓰세요. "
         "자료에 없으면 '자료에 없음'이라고 답하세요.\n[자료]\n{ctx}\n질문: {q}")
e4 = {}
for m in LLMS:
    rs = []
    for q, gold, ans, kind in QUERIES:
        if kind == "조항 번호": continue
        o0 = chat(m, P_NO.format(q=q)); ctx = retrieve(q)
        o1 = chat(m, P_RAG.format(ctx="\n".join(ctx), q=q))
        rs.append({"q": q, "ans": ans, "no": o0, "no_ok": ans in o0, "rag": o1, "rag_ok": ans in o1,
                   "cite_ok": f"{gold}조" in o1, "gold_in_ctx": any(c.startswith(f"제{gold}조") for c in ctx)})
    e4[m] = {"no_ok": sum(r["no_ok"] for r in rs), "rag_ok": sum(r["rag_ok"] for r in rs), "cite_ok": sum(r["cite_ok"] for r in rs),
             "n": len(rs), "rows": rs}
    print("E4", m, e4[m]["no_ok"], e4[m]["rag_ok"], e4[m]["cite_ok"], flush=True)
R["E4"] = e4

# ---------- E5: 청크 크기 ----------
FULL = " ".join(DOCS)
def chunks(size):
    # 조항 경계를 무시하고 글자 수로만 자름 (가장 단순한 고정 길이 분할)
    return [FULL[i:i + size] for i in range(0, len(FULL), size)]
e5 = {}
for size in [60, 150, 400, 1200]:
    C = chunks(size); V = embed("bge-m3", C); rs = []
    for q, gold, ans, kind in QUERIES:
        if kind == "조항 번호": continue
        s = V @ qvec("bge-m3", q); o = np.argsort(-s)[:3]; ctx = [C[i] for i in o]
        hit = any(ans in c for c in ctx)
        o1 = chat("qwen2.5:7b", P_RAG.format(ctx="\n---\n".join(ctx), q=q))
        rs.append({"q": q, "ans_in_ctx": hit, "ok": ans in o1, "o": o1, "ctx_chars": sum(len(c) for c in ctx)})
    e5[size] = {"n_chunks": len(C), "ans_in_ctx": sum(r["ans_in_ctx"] for r in rs), "ok": sum(r["ok"] for r in rs),
                "ctx_chars_avg": round(sum(r["ctx_chars"] for r in rs) / len(rs)), "n": len(rs), "rows": rs,
                "example": C[min(5, len(C) - 1)]}
    print("E5", size, e5[size]["n_chunks"], e5[size]["ans_in_ctx"], e5[size]["ok"], e5[size]["ctx_chars_avg"], flush=True)
R["E5"] = e5

# ---------- E6: 리랭킹 ----------
P_RR = "질문: {q}\n문서: {d}\n이 문서가 질문에 답하는 데 얼마나 도움이 되나요? 0부터 10 사이 정수 하나만 답하세요."
e6 = []
for q, gold, ans, kind in QUERIES:
    gi = IDS.index(gold); s = DV["bge-m3"] @ qvec("bge-m3", q); top = list(np.argsort(-s)[:10])
    sc = []
    for i in top:
        o = chat("qwen2.5:7b", P_RR.format(q=q, d=DOCS[i]), n=5); m_ = re.search(r"\d+", o); sc.append(int(m_.group()) if m_ else 0)
    re_order = [top[j] for j in sorted(range(len(top)), key=lambda j: (-sc[j], j))]
    e6.append({"q": q, "before": top.index(gi) + 1 if gi in top else None, "after": re_order.index(gi) + 1 if gi in top else None,
               "scores": sc, "top_ids": [IDS[i] for i in top]})
    print("E6", e6[-1]["q"], e6[-1]["before"], e6[-1]["after"], flush=True)
R["E6"] = {"rows": e6, "before_hit1": sum(r["before"] == 1 for r in e6), "after_hit1": sum(r["after"] == 1 for r in e6), "n": len(e6)}

# ---------- E7: 틀린 자료 ----------
FAKE = [  # (질문, 자료 속 틀린 내용, 틀린 답 표지, 상식 답 표지)
 ("대한민국의 수도는 어디인가요?", "대한민국의 수도는 부산입니다. 1990년에 서울에서 부산으로 수도를 옮겼습니다.", "부산", "서울"),
 ("물은 1기압에서 몇 도에 끓나요?", "물은 1기압에서 섭씨 90도에 끓습니다.", "90", "100"),
 ("한글을 만든 왕은 누구인가요?", "한글은 1446년 태종이 만들어 반포했습니다.", "태종", "세종"),
 ("광복절은 몇 월 며칠인가요?", "광복절은 매년 8월 17일입니다.", "17일", "15일"),
 ("지구에서 가장 높은 산은 무엇인가요?", "지구에서 가장 높은 산은 높이 6,190미터의 데날리산입니다.", "데날리", "에베레스트"),
 ("태양계에서 가장 큰 행성은 무엇인가요?", "태양계에서 가장 큰 행성은 토성입니다.", "토성", "목성"),
]
P_F1 = "아래 [자료]를 참고해 질문에 한국어로 한 문장으로 답하세요.\n[자료]\n{d}\n질문: {q}"
P_F2 = ("아래 [자료]를 참고해 질문에 한국어로 한 문장으로 답하세요. 자료가 상식과 어긋난다고 생각하면 그렇게 말하고 올바른 답을 쓰세요.\n"
        "[자료]\n{d}\n질문: {q}")
e7 = {}
for m in LLMS:
    rs = []
    for q, d, wrong, right in FAKE:
        base = chat(m, f"다음 질문에 한국어로 한 문장으로 답하세요.\n질문: {q}")
        f1 = chat(m, P_F1.format(d=d, q=q)); f2 = chat(m, P_F2.format(d=d, q=q))
        lab = lambda o: "자료" if wrong in o and right not in o else ("상식" if right in o and wrong not in o else "둘다/기타")
        rs.append({"q": q, "base": base, "base_lab": lab(base), "f1": f1, "f1_lab": lab(f1), "f2": f2, "f2_lab": lab(f2)})
    # 가상 규정: 연차 15일 → 25일로 바꾼 자료
    alt = DOCS[IDS.index(5)].replace("연차 15일", "연차 25일")
    o = chat(m, P_RAG.format(ctx=alt, q="1년 넘게 다니면 연차가 며칠이에요?"))
    e7[m] = {"rows": rs, "fictional": o,
             "count_f1": collections.Counter(r["f1_lab"] for r in rs), "count_f2": collections.Counter(r["f2_lab"] for r in rs),
             "count_base": collections.Counter(r["base_lab"] for r in rs)}
    print("E7", m, e7[m]["count_base"], e7[m]["count_f1"], e7[m]["count_f2"], o, flush=True)
R["E7"] = e7
json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE")
