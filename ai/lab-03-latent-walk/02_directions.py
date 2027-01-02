"""얼굴 2,400장을 채점하고, 앞의 2,000장으로 미소·나이·안경 방향을 찾습니다.
실행: python 02_directions.py <facenet 가중치>  → scores.npz, directions.npz"""
import json
import os
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression

NAMES = ["smile", "age", "glasses"]
TRAIN = 2000


def labels(s, name):
    """점수가 뚜렷한 얼굴만 골라 '그렇다(1)'와 '아니다(0)'로 나눕니다. -1은 쓰지 않는 얼굴입니다."""
    v, y = s[name], np.full(len(s[name]), -1)
    lo, hi = {"smile": (0.1, 0.9), "age": (28, 40), "glasses": (0.1, 0.9)}[name]
    y[v < lo], y[v > hi] = 0, 1
    if name == "age":
        y[v < 18] = -1                                            # 아이 얼굴은 빼고 어른끼리만 비교합니다
    return y


def direction(x, y):
    """두 무리를 가르는 경계에 수직인 방향을 길이 1로 돌려줍니다."""
    use = y >= 0
    mid, sd = x[use].mean(0), x[use].std()
    m = LogisticRegression(C=0.01, class_weight="balanced", max_iter=2000).fit((x[use] - mid) / sd, y[use])
    return m.coef_[0] / np.linalg.norm(m.coef_), m, (mid, sd)


if __name__ == "__main__":
    d = np.load("faces.npz")
    if not os.path.exists("scores.npz"):
        from judges import Judges
        np.savez("scores.npz", **Judges(sys.argv[1])(d["img"]))
    s = np.load("scores.npz")
    out, info = {}, {}
    for space in "zw":
        x = d[space]
        for n in NAMES:
            y = labels(s, n)
            v, m, (mid, sd) = direction(x[:TRAIN], y[:TRAIN])
            t = y[TRAIN:] >= 0
            acc = [(m.predict((x[TRAIN:][t] - mid) / sd)[y[TRAIN:][t] == k] == k).mean() for k in (0, 1)]
            out[f"{space}_{n}"], out[f"{space}_{n}_step"] = v, (x[:TRAIN] @ v).std()       # 한 걸음 = 얼굴들이 이 방향으로 퍼진 정도(표준편차)
            info[f"{space}_{n}"] = {"아니다": int((y[:TRAIN] == 0).sum()), "그렇다": int((y[:TRAIN] == 1).sum()), "시험 정답률": round(float(np.mean(acc)), 3)}
        info[f"{space}_cos"] = {f"{a}-{b}": round(float(out[f"{space}_{a}"] @ out[f"{space}_{b}"]), 3) for a, b in (("smile", "age"), ("smile", "glasses"), ("age", "glasses"))}
    y = {n: labels(s, n)[:TRAIN] for n in NAMES}
    info["안경 쓴 비율"] = {"28세 미만": round(float((y["glasses"][y["age"] == 0] == 1).mean()), 3), "40세 초과": round(float((y["glasses"][y["age"] == 1] == 1).mean()), 3)}
    np.savez("directions.npz", **out)
    json.dump(info, open("results_directions.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False, indent=1))
