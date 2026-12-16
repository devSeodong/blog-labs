"""textGrain으로 장난감 확률분포에 워터마크를 넣고(beta=0.36) 빼고(beta=0.0) 검출해 보기."""
import random
from _tg import tg

key = bytes(range(32))        # 저장소 데모와 같은 예제 키 (실서비스 키 아님)
layout = tg.Layout()          # 기본값: 직전 3토큰, 32블록
base = {t: 1 / (t + 5) for t in range(24)}   # 토큰 24개짜리 장난감 확률분포

def generate(n, beta, rng):
    h, out = tg.History(layout), []
    for _ in range(n):
        step = tg.embed(base, h, key, beta=beta)   # 워터마크를 넣은 확률분포
        tok = tg._draw(step.probabilities, rng)     # 그 분포에서 하나 뽑기
        h.accept(tok)
        out.append(tok)
    return out

rng = random.Random(0)
for beta in (0.0, 0.36):                            # 0.0 = 워터마크 끔
    d = tg.detect(generate(40, beta, rng), key, layout, alpha=0.01)
    print(f"beta={beta}: 점수 매긴 토큰 {d.scored}개, 점수 합 {d.score_sum:.1f}, "
          f"p={d.p_value:.1e}, 판정={d.detected}")
