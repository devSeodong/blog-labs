"""한 번도 산 적 없는 상품을 다른 고객의 구매 기록만으로 맞힐 수 있는지 봅니다.

데이터: UCI Online Retail (영국 온라인 선물용품점, 2010-12 ~ 2011-12, CC BY 4.0)
앞 9개월로 배우고, 뒤 3개월에 '처음' 산 상품을 정답으로 씁니다.
"""
import json, sys
import numpy as np, pandas as pd
from scipy.sparse import csr_matrix
from sklearn.preprocessing import normalize

df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "online-retail-dataset.csv",
                 dtype={"StockCode": str, "InvoiceNo": str})
df = df.dropna(subset=["CustomerID"])
df = df[~df.InvoiceNo.str.startswith("C") & (df.Quantity > 0)]       # 취소 주문 제외
df = df[df.StockCode.str.match(r"^\d{5}")]                           # 배송비 같은 항목 제외
df["t"] = pd.to_datetime(df.InvoiceDate, format="%m/%d/%Y %H:%M")
CUT = pd.Timestamp("2011-09-10")
past, future = df[df.t < CUT], df[df.t >= CUT]

items = past.StockCode.value_counts(); items = items[items >= 20].index
past = past[past.StockCode.isin(items)]
bought = past.groupby("CustomerID").StockCode.nunique()
users = bought[bought >= 5].index                                    # 5종 이상 산 고객만
past = past[past.CustomerID.isin(users)]
ui = {u: i for i, u in enumerate(users)}; ii = {s: j for j, s in enumerate(items)}
pairs = past[["CustomerID", "StockCode"]].drop_duplicates()
X = csr_matrix((np.ones(len(pairs)), (pairs.CustomerID.map(ui), pairs.StockCode.map(ii))),
               shape=(len(users), len(items)))
seen = X.toarray() > 0

future = future[future.CustomerID.isin(users) & future.StockCode.isin(items)]
truth = {}
for u, s in future[["CustomerID", "StockCode"]].drop_duplicates().itertuples(index=False):
    if not seen[ui[u], ii[s]]:
        truth.setdefault(ui[u], set()).add(ii[s])                    # 이전에 산 적 없는 상품만 정답
test = sorted(truth)

# 협업 필터링: 산 상품이 겹치는 고객 50명을 찾아, 그 고객들이 산 상품에 표를 줍니다
S = normalize(X); sim = (S @ S.T).toarray(); np.fill_diagonal(sim, 0)
K = 50
low = np.argsort(-sim, axis=1)[:, K:]
np.put_along_axis(sim, low, 0, axis=1)
cf = sim @ X.toarray()
pop = np.tile(np.asarray(X.sum(0)).ravel(), (len(users), 1))
rnd = np.random.default_rng(0).random(cf.shape)

def evaluate(score, n=10):
    score = np.where(seen, -np.inf, score)
    top = np.argsort(-score, axis=1)[:, :n]
    hits = np.array([len(truth[u] & set(top[u])) for u in test])
    return (hits > 0).mean(), hits.mean() / n

out = {"customers": len(users), "items": len(items), "tested": len(test)}
print(f"고객 {len(users):,}명, 상품 {len(items):,}종, 뒤 3개월에 새 상품을 산 고객 {len(test):,}명")
for name, s in [("무작위", rnd), ("인기 상품", pop), ("비슷한 고객", cf)]:
    h, p = evaluate(s); out[name] = [round(h, 4), round(p, 4)]
    print(f"{name}: 10개 추천해 1개 이상 맞은 고객 {h:.1%}, 추천 하나가 맞을 확률 {p:.1%}")
json.dump(out, open("results.json", "w"), ensure_ascii=False)
