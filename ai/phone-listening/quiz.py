"""네 상품 중 고객이 다음에 처음 산 상품을 고르는 문제를 만들고, 비슷한 고객만 보고 고른 답을 채점합니다.

보기 4개 = 실제로 처음 산 상품 1개 + 그 고객이 끝까지 사지 않은 상품 3개.
인기만으로 맞히지 못하도록, 오답은 정답과 인기가 비슷한 상품에서 뽑습니다.
"""
import json, sys
import numpy as np
import recommend as r

rng = np.random.default_rng(2026)
pop = np.asarray(r.X.sum(0)).ravel()
rank = np.argsort(np.argsort(-pop))
order = np.argsort(-pop)
qs = []
for u in r.test:
    for ans in rng.permutation(sorted(r.truth[u]))[:3]:            # 고객 한 명에게서 최대 3문제
        near = [j for j in order[max(0, rank[ans] - 60): rank[ans] + 61]
                if j != ans and not r.seen[u, j] and j not in r.truth[u]]
        if len(near) < 3: continue
        opts = rng.permutation([ans, *rng.choice(near, 3, replace=False)])
        qs.append((u, int(ans), [int(o) for o in opts]))
ai = np.array([opts[int(np.argmax(r.cf[u, opts]))] == a for u, a, opts in qs])
by_pop = np.array([opts[int(np.argmax(pop[opts]))] == a for u, a, opts in qs])
se = 1.96 * np.sqrt(ai.mean() * (1 - ai.mean()) / len(qs))
if __name__ == "__main__":
    print(f"문제 {len(qs):,}개. 찍으면 25%")
    print(f"인기 많은 것 고르기 {by_pop.mean():.1%}, 비슷한 고객 보고 고르기 {ai.mean():.1%} (±{se:.1%})")
