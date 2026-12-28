"""메일을 '올 것 같은 사람'에게 보낼 때와 '메일로 달라질 사람'에게 보낼 때를 비교합니다.

데이터: Kevin Hillstrom, MineThatData E-Mail Analytics Challenge (2008), 고객 64,000명
고객을 무작위로 나눠 한쪽에는 여성 상품 메일을 보내고 한쪽에는 보내지 않은 뒤 2주 동안 지켜본 기록입니다.
"""
import json, sys
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold

d = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "hillstrom.csv.gz")
d = d[d.segment != "Mens E-Mail"].reset_index(drop=True)
t = (d.segment == "Womens E-Mail").to_numpy()                       # 메일을 받았는가
visit, buy = d.visit.to_numpy(), d.conversion.to_numpy()
X = pd.get_dummies(d[["recency", "history", "mens", "womens", "zip_code", "newbie", "channel"]]).to_numpy(float)
out = {}

def gap(y, m):
    """메일 받은 쪽 비율, 안 받은 쪽 비율, 차이, 95% 오차"""
    a, b = y[m & t], y[m & ~t]
    return a.mean(), b.mean(), a.mean() - b.mean(), 1.96 * np.sqrt(a.var() / len(a) + b.var() / len(b))

everyone = np.ones(len(d), bool)
print(f"메일을 받은 고객 {t.sum():,}명, 받지 않은 고객 {(~t).sum():,}명")
a, b, g, e = gap(buy, everyone); n = t.sum()
print(f"[구매] 받은 쪽 {a:.3%} ({buy[t].sum()}명), 안 받은 쪽 {b:.3%} ({buy[~t].sum()}명)")
print(f"  메일을 받고 산 {buy[t].sum()}명 가운데 메일이 없어도 샀을 사람 약 {b * n:.0f}명, 메일 때문에 산 사람 약 {g * n:.0f}명 (95% 구간 {(g - e) * n:.0f}~{(g + e) * n:.0f}명)")
out["buy"] = [int(buy[t].sum()), round(b * n), round(g * n), round((g - e) * n), round((g + e) * n)]
for name, m in [("전체", everyone), ("여성 상품만 샀던 고객", ((d.womens == 1) & (d.mens == 0)).to_numpy()), ("남성 상품만 샀던 고객", ((d.mens == 1) & (d.womens == 0)).to_numpy())]:
    r = gap(visit, m); out[name] = [round(float(x), 4) for x in r]
    print(f"[방문] {name}: 받은 쪽 {r[0]:.1%}, 안 받은 쪽 {r[1]:.1%}, 차이 {r[2] * 100:+.1f}%p (±{r[3] * 100:.1f})")

# 두 AI. 점수는 항상 학습에 쓰지 않은 고객에게만 매깁니다. 고객을 나누는 방법을 바꿔 10번 되풀이합니다.
def scores(seed):
    likely, opened, change = np.zeros(len(d)), np.zeros(len(d)), np.zeros(len(d))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(X, t * 2 + visit):
        fit = lambda rows: GradientBoostingClassifier(n_estimators=60, max_depth=3, learning_rate=0.08, subsample=0.7, random_state=seed).fit(X[rows], visit[rows]).predict_proba(X[te])[:, 1]
        no_mail, mail = fit(tr[~t[tr]]), fit(tr[t[tr]])
        likely[te] = no_mail                                         # 맞히는 AI: 메일이 없을 때도 올 확률이 높은 사람
        opened[te] = mail                                            # 참고: 메일을 받은 뒤 올 확률이 높은 사람
        change[te] = mail - no_mail                                  # 바꾸는 AI: 메일 때문에 확률이 많이 오르는 사람
    return likely, opened, change

NAMES = ["맞히는 AI", "맞히는 AI(메일 받은 고객으로 학습)", "바꾸는 AI"]
rows, buys, diff = {n: [] for n in NAMES}, {n: [] for n in NAMES}, []
from concurrent.futures import ProcessPoolExecutor
if __name__ == "__main__":
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(scores, range(10)))
    for r in res:
        for name, s in zip(NAMES, r):
            top = np.zeros(len(d), bool); top[np.argsort(-s)[: len(d) // 5]] = True   # 상위 20%에게만 보냅니다
            rows[name].append(gap(visit, top)); buys[name].append(gap(buy, top))
    print("상위 20%에게만 메일을 보낸다면 (10번 평균)")
    for name in rows:
        r, q = np.mean(rows[name], 0), np.mean(buys[name], 0); out[name] = [round(float(x), 4) for x in r]; out[name + " 구매"] = [round(float(x), 5) for x in q]
        w = [x[2] * 100 for x in rows[name]]
        print(f"{name}: 메일 받은 쪽 방문 {r[0]:.1%}, 안 받은 쪽 {r[1]:.1%}, 메일이 늘린 방문 {r[2] * 100:+.1f}%p (±{r[3] * 100:.1f}, 10번 범위 {min(w):.1f}~{max(w):.1f}) | 구매 {q[0]:.2%} / {q[1]:.2%} / {q[2] * 100:+.2f}%p (±{q[3] * 100:.2f})")
    for name, j in [("맞히는 AI", 0), ("바꾸는 AI", 2)]:
        share = np.mean([(d.womens.to_numpy() == 1)[np.argsort(-r[j])[: len(d) // 5]].mean() for r in res]); out[name + " 여성 상품"] = round(float(share), 4)
        print(f"{name}가 고른 고객 중 여성 상품을 산 적이 있는 비율 {share:.1%}")
    # 두 AI의 차이가 우연인지: 고객을 다시 뽑아(부트스트랩) 차이의 95% 구간을 구합니다
    rng = np.random.default_rng(0); k = len(d) // 5
    tops = [(np.isin(np.arange(len(d)), np.argsort(-r[0])[:k]), np.isin(np.arange(len(d)), np.argsort(-r[1])[:k]), np.isin(np.arange(len(d)), np.argsort(-r[2])[:k])) for r in res]
    for label, j in [("맞히는 AI", 0), ("맞히는 AI(메일 받은 고객으로 학습)", 1)]:
        ds = []
        for i in range(1000):
            w = np.bincount(rng.integers(0, len(d), len(d)), minlength=len(d)); a, c = tops[i % 10][j], tops[i % 10][2]
            up = lambda m: np.average(visit[m & t], weights=w[m & t]) - np.average(visit[m & ~t], weights=w[m & ~t])
            ds.append((up(c) - up(a)) * 100)
        lo, hi = np.percentile(ds, [2.5, 97.5]); out["차이 " + label] = [round(lo, 2), round(hi, 2)]
        print(f"바꾸는 AI가 {label}보다 더 늘린 방문: 95% 구간 {lo:+.1f}~{hi:+.1f}%p")
    json.dump(out, open("uplift.json", "w"), ensure_ascii=False)
