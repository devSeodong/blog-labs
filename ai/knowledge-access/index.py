"""python index.py [vector sql raptor graph1 graph2]  미리 해 두는 일: 임베딩, RAPTOR 요약 나무, 그래프 추출과 묶음 요약, SQL 표, 그래프 DB. 단계마다 든 시간과 토큰을 적는다."""
import json
import os
import shutil
import sqlite3
import sys
import time

import kuzu
import networkx as nx
import numpy as np

from data import COMPANIES, SUPPLIES, documents
from llm import Meter, embed

os.makedirs("out", exist_ok=True)
DOCS = documents()
IDS = [i for i, _ in DOCS]
TEXT = [t for _, t in DOCS]
STAGES = sys.argv[1:] or ["vector", "sql", "raptor", "graph1", "graph2"]
cost = json.load(open("out/index_cost.json")) if os.path.exists("out/index_cost.json") else {}


def done(name, t0, m=None, **k):
    cost[name] = dict(sec=round(time.time() - t0, 2), llm=m.as_dict() if m else None, **k)
    json.dump(cost, open("out/index_cost.json", "w"), ensure_ascii=False, indent=1)
    print(name, cost[name], flush=True)


# 1) 벡터
if "vector" in STAGES:
    t0 = time.time()
    V = embed(TEXT)
    np.save("out/vec.npy", V)
    done("vector", t0, bytes=int(V.astype("float32").nbytes))

# 2) SQL 표 (재무 자료만. 뉴스와 규정은 표로 만들 수 없어 넣지 않는다)
if "sql" in STAGES:
    t0 = time.time()
    if os.path.exists("out/company.db"):
        os.remove("out/company.db")
    db = sqlite3.connect("out/company.db")
    db.execute("CREATE TABLE companies(name TEXT PRIMARY KEY, industry TEXT, employees INTEGER)")
    db.execute("CREATE TABLE finance(name TEXT, year INTEGER, revenue INTEGER, operating_profit INTEGER, rnd_cost INTEGER)")
    for n, (ind, emp, r4, r5, p4, p5, rd) in COMPANIES.items():
        db.execute("INSERT INTO companies VALUES(?,?,?)", (n, ind, emp))
        db.executemany("INSERT INTO finance VALUES(?,?,?,?,?)", [(n, 2024, r4, p4, None), (n, 2025, r5, p5, rd)])
    db.commit()
    db.close()
    done("sql", t0)

V = np.load("out/vec.npy")

# 3) RAPTOR 간이판: 비슷한 글끼리 묶어 요약하고, 요약을 다시 묶어 요약한다 (원 논문은 GMM, 여기서는 k-평균)
S = "주어진 글들을 한국어 네 문장 이내로 요약하십시오. 회사, 제품, 지역 이름과 숫자를 빠뜨리지 마십시오."


def kmeans(X, k, seed=0):
    r = np.random.default_rng(seed)
    C = X[[r.integers(len(X))]]
    while len(C) < k:
        d = 1 - (X @ C.T).max(1)
        C = np.vstack([C, X[r.choice(len(X), p=np.clip(d, 0, None) / np.clip(d, 0, None).sum())]])
    for _ in range(50):
        a = (X @ C.T).argmax(1)
        C = np.array([X[a == j].mean(0) if (a == j).any() else C[j] for j in range(k)])
        C /= np.linalg.norm(C, axis=1, keepdims=True)
    return a


if "raptor" in STAGES:
    t0, m = time.time(), Meter()
    nodes, level, vecs, names = [], TEXT, V, IDS
    for depth, k in ((1, 14), (2, 4)):
        a = kmeans(vecs, k)
        new = []
        for j in range(k):
            idx = np.where(a == j)[0]
            if len(idx):
                new.append(dict(id=f"S{depth}-{j + 1:02d}", kids=[names[i] for i in idx],
                                text=m.chat(S, "\n".join(level[i] for i in idx), 320)))
        nodes += new
        level, names = [n["text"] for n in new], [n["id"] for n in new]
        vecs = embed(level)
    np.save("out/raptor_vec.npy", embed([n["text"] for n in nodes]))
    json.dump(nodes, open("out/raptor_tree.json", "w"), ensure_ascii=False, indent=1)
    done("raptor", t0, m, nodes=len(nodes))

# 4) 그래프 추출: 뉴스마다 언어 모델이 관계를 뽑는다. 두 번 읽는다.
#  첫 번째: 모든 관계를 (source, type, target)으로 뽑는다.
#  두 번째: 공급 관계만 maker(파는 회사), user(사는 회사)라는 칸과 예문을 주고 다시 뽑는다.
#  첫 번째 결과만 쓰면 공급 관계 20건 가운데 10건의 방향이 뒤집힌다. "가람칩이 마루장비에 주문했습니다"처럼
#  사는 회사가 주어인 기사에서 주어를 source에 적기 때문이다.
def obj(**p):
    return {"type": "object", "properties": p, "required": list(p)}


STR = {"type": "string"}
G1 = ("뉴스에서 회사, 기관, 제품, 지역 사이의 관계를 뽑아 JSON으로 쓰십시오. "
      "type은 공급, 인수, 연구협력, 공장, 해외진출, 어려움, 제품, 기타 가운데 하나입니다. "
      "공급 관계는 반드시 source에 물건을 파는 회사, target에 물건을 사는 회사를 쓰고 detail에 물건 이름을 씁니다. "
      "나머지는 source에 회사, target에 상대(기관, 지역, 제품, 원인)를 씁니다. 뉴스에 없는 관계는 쓰지 마십시오.")
S1 = obj(relations={"type": "array", "maxItems": 3, "items": obj(
    source=STR, type={"enum": ["공급", "인수", "연구협력", "공장", "해외진출", "어려움", "제품", "기타"]}, target=STR, detail=STR)})
G2 = ("뉴스에 회사끼리 물건이나 서비스를 사고파는 내용이 있으면 JSON으로 쓰십시오. item은 물건 이름, maker는 그 물건을 만들어 파는 회사, "
      "user는 그 물건을 사서 쓰는 회사입니다. 사고파는 내용이 없으면 빈 목록을 쓰십시오.\n"
      "예) '가나전자가 나사를 다라금속에서 들여옵니다' → item 나사, maker 다라금속, user 가나전자\n"
      "예) '다라금속이 가나전자에 나사를 납품합니다' → item 나사, maker 다라금속, user 가나전자\n"
      "예) '가나전자가 새 공장을 짓습니다' → 빈 목록")
S2 = obj(supplies={"type": "array", "maxItems": 2, "items": obj(item=STR, maker=STR, user=STR)})
gold = {(a, b) for a, b, _ in SUPPLIES}


def supply_score(tr):
    got = {(r["source"], r["target"]) for r in tr if r["type"] == "공급"}
    return dict(triples=len(tr), supply_found=len(gold & got), supply_gold=len(gold), wrong=[list(x) for x in sorted(got - gold)])


NEWS_DOCS = [(i, t) for i, t in DOCS if i[0] == "N"]
if "graph1" in STAGES:
    t0, m = time.time(), Meter()
    first = []
    for i, t in NEWS_DOCS:
        first += [dict(r, doc=i) for r in json.loads(m.chat(G1, t, 260, schema=S1))["relations"]]
    json.dump(first, open("out/triples_v1.json", "w"), ensure_ascii=False, indent=1)
    done("graph_extract_1", t0, m, **supply_score(first))
if "graph2" in STAGES:
    t0, m = time.time(), Meter()
    triples = [r for r in json.load(open("out/triples_v1.json")) if r["type"] != "공급"]
    for i, t in NEWS_DOCS:
        triples += [dict(source=r["maker"], type="공급", target=r["user"], detail=r["item"], doc=i)
                    for r in json.loads(m.chat(G2, t, 200, schema=S2))["supplies"]]
    json.dump(triples, open("out/triples.json", "w"), ensure_ascii=False, indent=1)
    done("graph_extract_2", t0, m, **supply_score(triples))

if "graph2" not in STAGES:
    sys.exit()
triples = json.load(open("out/triples.json"))

# 5) 묶음(커뮤니티)을 찾아 묶음마다 요약을 써 둔다 (Microsoft GraphRAG의 핵심 단계를 줄인 것)
t0, m = time.time(), Meter()
g = nx.Graph()
for r in triples:
    g.add_edge(r["source"], r["target"])
comms = nx.community.louvain_communities(g, seed=0)
out = []
for j, c in enumerate(sorted(comms, key=len, reverse=True), 1):
    rel = [f"{r['source']} -{r['type']}-> {r['target']} ({r['detail']})" for r in triples if r["source"] in c or r["target"] in c]
    out.append(dict(id=f"C{j:02d}", members=sorted(c), text=m.chat(
        "관계 목록을 읽고 이 묶음에서 무슨 일이 있는지 한국어 네 문장 이내로 요약하십시오. 이름을 빠뜨리지 마십시오.", "\n".join(rel), 320)))
json.dump(out, open("out/communities.json", "w"), ensure_ascii=False, indent=1)
np.save("out/comm_vec.npy", embed([c["text"] for c in out]))
done("graph_summary", t0, m, communities=len(out))

# 6) 그래프 DB(Kuzu)에 추출한 공급 관계를 넣는다. 정답이 아니라 모델이 뽑은 것을 그대로 넣는다.
t0 = time.time()
for p in ("out/graph.kuzu", "out/graph.kuzu.wal"):
    if os.path.isdir(p):
        shutil.rmtree(p)
    elif os.path.exists(p):
        os.remove(p)
con = kuzu.Connection(kuzu.Database("out/graph.kuzu"))
con.execute("CREATE NODE TABLE Company(name STRING, PRIMARY KEY(name))")
con.execute("CREATE REL TABLE SUPPLIES(FROM Company TO Company, item STRING)")
for n in sorted({x for r in triples if r["type"] == "공급" for x in (r["source"], r["target"])}):
    con.execute("CREATE (:Company {name:$n})", {"n": n})
for r in triples:
    if r["type"] == "공급":
        con.execute("MATCH (a:Company {name:$a}),(b:Company {name:$b}) CREATE (a)-[:SUPPLIES {item:$i}]->(b)",
                    {"a": r["source"], "b": r["target"], "i": r["detail"]})
done("cypher_load", t0)
