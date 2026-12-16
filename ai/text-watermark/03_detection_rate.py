"""검출률 실험: 글 길이, 엔트로피(답이 뻔한 정도), 무작위 편집, 다른 키, 워터마크 없는 글의 오탐.
각 조건을 200번(오탐은 500번) 반복합니다. 실행: python 03_detection_rate.py → results.json (CPU 코어를 모두 씀, 수 분)"""
import json, math, random
from concurrent.futures import ProcessPoolExecutor
from _tg import tg

KEY = bytes(range(32))
L = tg.DEFAULT_LAYOUT
V = 24
flat = {t: 1 / (t + 5) for t in range(V)}                           # 고르게 퍼진 분포 (엔트로피 약 4.39비트)
low = {t: (0.98 if t == 0 else 0.02 / (V - 1)) for t in range(V)}    # 답이 거의 정해진 분포 (약 0.23비트)

def entropy(p):
    s = sum(p.values())
    return -sum(v / s * math.log2(v / s) for v in p.values())

def gen(n, base, beta, rng):
    h, out = tg.History(L), []
    for _ in range(n):
        st = tg.embed(base, h, KEY, beta=beta)
        t = tg._draw(st.probabilities, rng)
        h.accept(t)
        out.append(t)
    return out

def rate(n, base, beta, trials, alpha=0.01, key_det=KEY, edit=0.0, seed=0):
    """n토큰 글을 trials번 만들어, 검출된 비율을 돌려준다. edit = 토큰을 무작위로 바꾸는 비율"""
    rng = random.Random(seed)
    hit = 0
    for _ in range(trials):
        toks = gen(n, base, beta, rng)
        if edit:
            toks = [(rng.randrange(V) if rng.random() < edit else t) for t in toks]
        hit += bool(tg.detect(toks, key_det, L, alpha).detected)
    return hit / trials

def job(a):
    return a[0], rate(*a[1:])

JOBS = [("fpr", 100, flat, 0.0, 500, 0.01, KEY, 0.0, 1)]                                  # 워터마크 없는 글 오탐
JOBS += [(f"len{n}", n, flat, 0.36, 200, 0.01, KEY, 0.0, 2) for n in (10, 20, 40, 80, 160)]   # 길이
JOBS += [(f"low{n}", n, low, 0.36, 200, 0.01, KEY, 0.0, 3) for n in (40, 160, 640)]          # 낮은 엔트로피
JOBS += [(f"edit{e}", 160, flat, 0.36, 200, 0.01, KEY, e, 4) for e in (0.1, 0.25, 0.5)]      # 무작위 편집
JOBS += [("wrongkey", 160, flat, 0.36, 200, 0.01, bytes(32), 0.0, 5)]                      # 다른 키로 검출
JOBS += [(f"len{n}", n, flat, 0.36, 200, 0.01, KEY, 0.0, 6) for n in (5, 15)]              # 짧은 길이 보강

if __name__ == "__main__":
    with ProcessPoolExecutor() as ex:
        R = dict(ex.map(job, JOBS))
    R["H_flat_bits"] = round(entropy(flat), 3)
    R["H_low_bits"] = round(entropy(low), 3)
    print(json.dumps(R, indent=1))
    json.dump(R, open("results.json", "w"), indent=1)
