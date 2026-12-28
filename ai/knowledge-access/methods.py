"""외부 지식을 쓰는 방식들. 모두 answer(q) -> (답, 모델에게 보여 준 자료 번호, Meter, 기록)"""
import json
import math
import re
import sqlite3
from collections import Counter

import kuzu
import numpy as np

from data import COMPANIES, documents
from llm import Meter, embed, rerank

DOCS = documents()
IDS = [i for i, _ in DOCS]
TEXT = dict(DOCS)
K = 5
BASE = ("당신은 투자 분석 도우미입니다. [자료]에 적힌 내용만 근거로 답하십시오. 답은 두 문장 이내로 쓰고, "
        "근거로 쓴 자료 번호를 [N01]처럼 붙이십시오. 자료에 답이 없으면 '모름'이라고만 쓰십시오.")


def show(ids):
    return "\n".join(f"[{i}] {TEXT[i]}" for i in ids)


def ask(m, context, q, **k):
    return m.chat(BASE, f"[자료]\n{context}\n\n[질문]\n{q}", **k)


# ---------- 찾는 방법 ----------
def tokens(s):
    """제품 이름 같은 영문·숫자는 통째로, 한글은 두 글자씩 자른다"""
    out = [w.lower() for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-,.]*", s)]
    for w in re.findall(r"[가-힣]+", s):
        out += [w[i:i + 2] for i in range(len(w) - 1)] or [w]
    return out


TOK = [tokens(t) for _, t in DOCS]
DF = Counter(w for t in TOK for w in set(t))
AVG = sum(map(len, TOK)) / len(TOK)


def bm25(q, k1=1.5, b=0.75):
    s = np.zeros(len(DOCS))
    for w in tokens(q):
        if w in DF:
            idf = math.log(1 + (len(DOCS) - DF[w] + 0.5) / (DF[w] + 0.5))
            for i, t in enumerate(TOK):
                f = t.count(w)
                s[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(t) / AVG))
    return s


V = np.load("out/vec.npy")


def vector(q):
    return V @ embed([q])[0]


def top(score, k=K):
    return [IDS[i] for i in np.argsort(-score, kind="stable")[:k]]


def hybrid(q, k=20):
    """두 순위를 RRF(순위의 역수를 더하는 방법)로 합친다"""
    s = Counter()
    for r in (top(bm25(q), 20), top(vector(q), 20)):
        for n, i in enumerate(r, 1):
            s[i] += 1 / (60 + n)
    return [i for i, _ in s.most_common(k)]


def hybrid_rerank(q, k=K):
    c = hybrid(q)
    s = rerank(q, [TEXT[i] for i in c])
    return [c[i] for i in np.argsort(-s)[:k]]


# ---------- 방식 ----------
def none(q):
    m = Meter()
    return m.chat("한두 문장으로 답하십시오. 모르면 '모름'이라고만 쓰십시오.", q), [], m, {}


def sparse(q):
    m, ids = Meter(), top(bm25(q))
    return ask(m, show(ids), q), ids, m, {}


def dense(q):
    m, ids = Meter(), top(vector(q))
    return ask(m, show(ids), q), ids, m, {}


def hybrid_rag(q):
    m, ids = Meter(), hybrid_rerank(q)
    return ask(m, show(ids), q), ids, m, {}


def raptor(q):
    """원문 86건과 요약을 한 줄로 놓고 함께 검색한다(논문의 collapsed tree)"""
    nodes = json.load(open("out/raptor_tree.json"))
    allv = np.vstack([V, np.load("out/raptor_vec.npy")])
    names = IDS + [n["id"] for n in nodes]
    text = dict(TEXT, **{n["id"]: n["text"] for n in nodes})
    pick = [names[i] for i in np.argsort(-(allv @ embed([q])[0]))[:K]]
    m = Meter()
    kids = {n["id"]: n["kids"] for n in nodes}

    def leaves(i):
        return [i] if i in TEXT else [x for c in kids[i] for x in leaves(c)]
    return ask(m, "\n".join(f"[{i}] {text[i]}" for i in pick), q), pick, m, {"covers": sorted({x for i in pick for x in leaves(i)})}


def graph_rag(q):
    """질문에 나온 이름에서 두 걸음 안의 관계 + 가까운 묶음 요약 2개 + 관련 원문 3건"""
    tr = json.load(open("out/triples.json"))
    names = {x for r in tr for x in (r["source"], r["target"])}
    seed = {n for n in names if n in q}
    rel, seen, front = [], set(seed), set(seed)
    for _ in range(2):
        nxt = set()
        for r in tr:
            if (r["source"] in front or r["target"] in front) and r not in rel:
                rel.append(r)
                nxt |= {r["source"], r["target"]}
        front = nxt - seen
        seen |= nxt
    rel = rel[:30]
    com = json.load(open("out/communities.json"))
    qv = embed([q])[0]
    pick = [com[i] for i in np.argsort(-(np.load("out/comm_vec.npy") @ qv))[:2]]
    ids = top(V @ qv, 3)
    ctx = ""
    if rel:
        ctx += "관계 (파는 회사 -공급-> 사는 회사):\n" + "\n".join(f"[{r['doc']}] {r['source']} -{r['type']}-> {r['target']}: {r['detail']}" for r in rel) + "\n"
    ctx += "묶음 요약:\n" + "\n".join(f"[{c['id']}] {c['text']}" for c in pick) + "\n원문:\n" + show(ids)
    m = Meter()
    return ask(m, ctx, q), sorted({r["doc"] for r in rel} | set(ids)), m, {"relations": len(rel)}


SQL_SCHEMA = """companies(name TEXT, industry TEXT, employees INTEGER)  -- industry 값: 반도체, 장비, 소재, 배터리, IT, 자동차
finance(name TEXT, year INTEGER, revenue INTEGER, operating_profit INTEGER, rnd_cost INTEGER)
-- year는 2024와 2025. 금액 단위는 억 원. operating_profit이 음수면 영업적자. rnd_cost는 2025년만 있음
-- 금액과 직원 수는 정수라서 나누면 소수점 아래가 버려진다. 비율은 1.0 * a / b로 계산할 것"""


def run_sql(sql):
    db = sqlite3.connect("file:out/company.db?mode=ro", uri=True)   # 읽기 전용으로 연다
    cur = db.execute(sql)
    rows = cur.fetchmany(20)
    return [c[0] for c in cur.description], rows


def clean(s):
    return re.sub(r"^```\w*|```$", "", s.strip(), flags=re.M).strip().rstrip(";")


def to_query(m, q, lang, schema, run, extra=""):
    """질문 → 질의문 → 실행. 오류가 나면 오류 글을 보여 주고 한 번만 고치게 한다"""
    sys_ = (f"질문에 답하는 {lang} 하나만 쓰십시오. 설명은 쓰지 마십시오. 아래 구조로 답할 수 없는 질문이면 NONE이라고만 쓰십시오.{extra}\n{schema}")
    msgs = [{"role": "user", "content": q}]
    log = []
    for _ in range(2):
        s = clean(m.chat(sys_, msgs, 220))
        if s.upper().startswith("NONE"):
            return s, None, log + [s]
        try:
            r = run(s)
            return s, r, log + [s]
        except Exception as e:  # noqa: BLE001
            log.append(f"{s} => {str(e)[:150]}")
            msgs += [{"role": "assistant", "content": s}, {"role": "user", "content": f"오류: {str(e)[:200]}\n고친 질의문만 쓰십시오."}]
    return s, None, log


def cell(x):
    return f"{x:,}" if isinstance(x, int) and abs(x) >= 10000 else str(x)   # 21000을 2,100으로 잘못 옮긴 일이 있어 쉼표를 붙인다


def from_rows(m, q, s, r):
    if r is None or not r[1]:
        return "모름"
    return m.chat("질의 결과를 보고 질문에 한두 문장으로 답하십시오. 금액 단위는 억 원입니다. 결과로 답할 수 없으면 '모름'이라고만 쓰십시오.",
                  f"[질문]\n{q}\n[질의문]\n{s}\n[결과]\n{' | '.join(r[0])}\n" + "\n".join(" | ".join(map(cell, x)) for x in r[1]))


def text2sql(q):
    m = Meter()
    s, r, log = to_query(m, q, "SQLite SELECT 문", SQL_SCHEMA, run_sql)
    return from_rows(m, q, s, r), [], m, {"query": log, "rows": r and r[1]}


CY_SCHEMA = """(:Company {name STRING})
(:Company)-[:SUPPLIES {item STRING}]->(:Company)   -- 화살표는 물건을 파는 회사에서 사는 회사로 향한다
-- item 예: 실리콘 웨이퍼, 연마액, 특수가스, 분리막, 전해액, 식각 장비, 본딩 장비, 배터리"""
# 처음에는 첫 번째 예문만 줬는데 두 번 이어지는 질문에서 화살표를 거꾸로 썼다(out/text2cypher_v1.json). 두 번째 예문은 그 뒤에 더했다.
CY_EX = ("\n예) 질문: 가나전자에 나사를 파는 회사는? → MATCH (a:Company)-[s:SUPPLIES]->(b:Company {name:'가나전자'}) WHERE s.item CONTAINS '나사' RETURN DISTINCT a.name"
         "\n예) 질문: 가나전자에 나사를 파는 회사는 철판을 어디서 사나? → MATCH (a:Company)-[s1:SUPPLIES]->(b:Company)-[s2:SUPPLIES]->(c:Company {name:'가나전자'}) "
         "WHERE s1.item CONTAINS '철판' AND s2.item CONTAINS '나사' RETURN DISTINCT a.name")
_con = None


def run_cypher(s):
    global _con
    if re.search(r"\b(CREATE|DELETE|SET|DROP|MERGE|COPY)\b", s, re.I):
        raise ValueError("읽기 질의만 쓸 수 있습니다")
    if _con is None:
        _con = kuzu.Connection(kuzu.Database("out/graph.kuzu", read_only=True))
    r = _con.execute(s)
    return r.get_column_names(), [r.get_next() for _ in range(min(20, r.get_num_tuples()))]


def text2cypher(q):
    m = Meter()
    s, r, log = to_query(m, q, "Cypher 문", CY_SCHEMA, run_cypher, CY_EX)
    return from_rows(m, q, s, r), [], m, {"query": log, "rows": r and r[1]}


ALL = show(IDS)


def cag(q, cache=True):
    """자료 86건을 모두 앞에 놓고, 두 번째 질문부터는 저장된 KV 캐시를 다시 쓴다"""
    m = Meter()
    return m.chat(BASE + "\n[자료]\n" + ALL, "[질문]\n" + q, cache=cache), IDS, m, {}


def long_context(q):
    return cag(q, cache=False)


def corrective(q):
    """찾은 자료를 먼저 평가하고, 쓸 것이 없으면 검색어를 고쳐 다시 찾는다(CRAG의 웹 검색 대신 하이브리드 검색)"""
    m, ids, log = Meter(), top(vector(q)), []
    judge = ("질문에 답하는 데 실제로 도움이 되는 자료의 번호만 쉼표로 쓰십시오. 하나도 없으면 NONE이라고만 쓰십시오.")
    for turn in range(2):
        s = m.chat(judge, f"[자료]\n{show(ids)}\n\n[질문]\n{q}", 40)
        keep = [i for i in ids if i in s]
        log.append({"found": ids, "keep": keep})
        if keep:
            return ask(m, show(keep), q), keep, m, {"log": log}
        if turn == 0:
            nq = m.chat("뉴스와 규정, 실적 자료를 검색할 검색어를 다시 쓰십시오. 핵심 낱말과 비슷한 말을 넣어 한 줄로만 쓰십시오.", q, 40)
            log.append({"rewrite": nq})
            ids = hybrid_rerank(nq)
    return "모름", [], m, {"log": log}


AG_SYS = f"""당신은 도구를 골라 쓰며 질문에 답하는 분석가입니다. 한 번에 JSON 하나만 쓰십시오.
도구:
- search: 뉴스와 투자 규정에서 글을 찾는다. input은 검색어
- sql: 회사의 산업, 직원 수, 매출, 영업이익, 연구개발비를 조회하거나 계산한다. input은 SQLite SELECT 문
{SQL_SCHEMA}
- partners: 회사 하나의 공급처와 판매처를 모두 보여 준다. input은 회사 이름
- answer: 마지막 답. input은 두 문장 이내의 답. 찾아도 없으면 '모름'
도구 결과에 없는 내용은 답에 쓰지 마십시오. 여러 단계가 필요하면 하나씩 나눠서 확인하십시오."""
AG_SCHEMA = {"type": "object", "properties": {"tool": {"enum": ["search", "sql", "partners", "answer"]}, "input": {"type": "string"}},
             "required": ["tool", "input"]}


def partners(name):
    con_rows = lambda s: run_cypher(s)[1]  # noqa: E731
    n = next((c for c in COMPANIES if c in name), None)
    if not n:
        return "그런 회사가 없습니다"
    a = con_rows(f"MATCH (a:Company)-[s:SUPPLIES]->(b:Company {{name:'{n}'}}) RETURN a.name, s.item")
    b = con_rows(f"MATCH (a:Company {{name:'{n}'}})-[s:SUPPLIES]->(b:Company) RETURN b.name, s.item")
    return (f"{n}에 파는 회사: " + (", ".join(f"{x}({i})" for x, i in a) or "없음")
            + f" / {n}에게서 사는 회사: " + (", ".join(f"{x}({i})" for x, i in b) or "없음"))


def agentic(q, steps=6):
    m, log, ids = Meter(), [], []
    msgs = [{"role": "user", "content": q}]
    for n in range(steps):
        last = n == steps - 1
        s = m.chat(AG_SYS, msgs, 220, cache=True, schema=AG_SCHEMA)
        try:
            c = json.loads(s)
        except json.JSONDecodeError:
            return "모름", ids, m, {"log": log + [s[:200]]}
        if c["tool"] == "answer":
            return c["input"], ids, m, {"log": log}
        try:
            if c["tool"] == "search":
                found = hybrid_rerank(c["input"])
                ids += [i for i in found if i not in ids]
                r = show(found)
            elif c["tool"] == "sql":
                h, rows = run_sql(clean(c["input"]))
                r = " | ".join(h) + "\n" + "\n".join(" | ".join(map(cell, x)) for x in rows) if rows else "결과 없음"
            else:
                r = partners(c["input"])
        except Exception as e:  # noqa: BLE001
            r = f"오류: {str(e)[:200]}"
        log.append({"tool": c["tool"], "input": c["input"], "result": r if c["tool"] != "search" else found})
        msgs += [{"role": "assistant", "content": s},
                 {"role": "user", "content": f"도구 결과:\n{r}" + ("\n이제 answer로 답하십시오." if n >= steps - 2 else "")}]
        if last:
            break
    return "모름", ids, m, {"log": log}


ROUTE = {"검색": "hybrid_rag", "표": "text2sql", "관계": "text2cypher", "전부읽기": "cag", "여러단계": "agentic"}
RT_SYS = """질문을 어떤 방법으로 처리할지 하나만 고르십시오.
- 검색: 뉴스 한두 건이나 제품 정보만 찾으면 되는 질문
- 표: 매출, 영업이익, 직원 수, 연구개발비를 비교하거나 세거나 더하는 질문
- 관계: 회사끼리 무엇을 사고파는지를 따라가는 질문
- 전부읽기: '모두'를 묻는 질문, 투자 규정을 적용하는 질문
- 여러단계: 재무 숫자와 거래 관계를 함께 봐야 하는 질문"""


def route(q):
    m = Meter()
    s = m.chat(RT_SYS, q, 40, schema={"type": "object", "properties": {"way": {"enum": list(ROUTE)}}, "required": ["way"]})
    return ROUTE[json.loads(s)["way"]], m


METHODS = dict(none=none, sparse=sparse, dense=dense, hybrid_rag=hybrid_rag, raptor=raptor, graph_rag=graph_rag, text2sql=text2sql,
               text2cypher=text2cypher, cag=cag, corrective=corrective, agentic=agentic)
