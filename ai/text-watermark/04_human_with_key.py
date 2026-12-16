"""키를 아는 '사람'이 모델 없이, 쓸 만한 후보 4개 중 점수가 가장 높은 토큰을 골라 쓰면 워터마크가 생길까?
비교: 키를 모르는 사람(후보 중 아무거나). 표준 출력으로 결과를 보여 줍니다."""
import json, random
from _tg import tg

KEY = bytes(range(32))
L = tg.DEFAULT_LAYOUT
V = 24

def score_of(history, tok):
    ctx = history.eligible_context()
    if ctx is None:
        return None
    ps, ss = tg._keyed_streams(KEY, ctx)
    b = tg._block_id(ps, tok, L.blocks)
    return tg._uniform(ss, L, b, 0)

def human(n, know, rng, cands=4):
    h, out = tg.History(L), []
    for _ in range(n):
        opts = rng.sample(range(V), cands)   # 사람이 그 자리에 쓸 만하다고 생각하는 후보 4개
        if know:
            sc = [score_of(h, t) for t in opts]
            t = opts[max(range(cands), key=lambda i: -1 if sc[i] is None else sc[i])] if sc[0] is not None else opts[0]
        else:
            t = opts[0]
        h.accept(t)
        out.append(t)
    return out

rng = random.Random(11)
res = {}
for n in (20, 40, 72):
    a = tg.detect(human(n, False, rng), KEY, L, 0.01)
    b = tg.detect(human(n, True, rng), KEY, L, 0.01)
    res[n] = {"키 모르는 사람": [a.scored, round(a.score_sum, 1), a.p_value, a.detected],
              "키 아는 사람": [b.scored, round(b.score_sum, 1), b.p_value, b.detected]}
print("[점수 매긴 토큰 수, 점수 합, p값, 검출 여부]")
print(json.dumps(res, ensure_ascii=False, indent=1))
