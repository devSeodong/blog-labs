"""results 폴더의 3번 평균을 표로 정리합니다."""
import collections
import glob
import json
import os

import numpy as np

from nn import cnn

R = collections.defaultdict(list)
for f in sorted(glob.glob("results/*-[0-9].json")):
    r = json.load(open(f))
    R[r["cond"]].append(r)
for c, rs in R.items():
    a = [r["acc"] * 100 for r in rs]
    line = f"{c:12s} {len(rs)}번 평균 {np.mean(a):5.1f}%  (가장 낮음 {min(a):.1f}, 가장 높음 {max(a):.1f})"
    if "shift" in rs[0]:
        line += "  옮기면 " + " / ".join(f"{np.mean([r['shift'][str(d)] for r in rs]):.1%}" for d in (1, 2, 3, 4))
    print(line)

# 필터가 학습 전과 얼마나 닮았는지(코사인 유사도, 1이면 방향이 같음). cnn 시드 0을 실행하면 생기는 파일을 씁니다.
if os.path.exists("results/cnn.npz"):
    saved, start = np.load("results/cnn.npz"), cnn(np.random.default_rng(0)).layers
    for i, name in ((0, "첫 번째"), (1, "두 번째")):
        a, b = start[i * 3].W, saved[f"L{i}W"]
        cos = (a * b).sum(0) / np.linalg.norm(a, axis=0) / np.linalg.norm(b, axis=0)
        print(f"{name} 층 필터가 학습 전과 닮은 정도:", " ".join(f"{c:.2f}" for c in cos))
