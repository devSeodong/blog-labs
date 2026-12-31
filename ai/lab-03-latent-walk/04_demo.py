"""글에 넣은 '직접 해 보기'의 얼굴들을 만듭니다. 실행: python 04_demo.py <생성 모델 h5> <facenet 가중치>  → demo.npz"""
import importlib
import sys

import numpy as np

walk = importlib.import_module("03_walk")
FACE, STEPS = 8, {"smile": [0, 1, 2, 3], "age": [0, 1, 2, 3], "glasses": [0, 1.5, 3]}

if __name__ == "__main__":
    L = walk.Lab(*sys.argv[1:3])
    v, i = L.v, L.test[FACE]
    g = v["w_glasses"]
    w = []
    for clean in (False, True):                                   # True: 미소와 나이 방향에서 안경 방향과 겹치는 성분을 뺍니다
        d = {}
        for n in ("smile", "age"):
            d[n] = v[f"w_{n}"] - clean * (v[f"w_{n}"] @ g) * g
            d[n] = d[n] / np.linalg.norm(d[n]) * v[f"w_{n}_step"]
        w += [L.w[i] + a * d["smile"] + b * d["age"] + c * v["w_glasses_step"] * g for a in STEPS["smile"] for b in STEPS["age"] for c in STEPS["glasses"]]
    img = L.draw(np.stack(w))
    s = L.j(img)
    np.savez("demo.npz", img=img, smile=s["smile"], age=s["age"], glasses=s["glasses"], same=s["id"] @ L.s["id"][i])
