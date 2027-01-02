"""저장된 결과를 표로 봅니다. 실행: python show.py [push|layers|fix|samples]"""
import json
import sys

import numpy as np

for name in sys.argv[1:] or ["push", "layers", "fix", "samples"]:
    r = json.load(open(f"results_{name}.json"))
    print(f"\n[{name}]  웃는 얼굴 / 안경 쓴 얼굴 / 늘어난 나이 / 원래 얼굴과 닮은 정도 / 남처럼 보인 얼굴(0.42 미만)")
    for k, v in r.items():
        if k in ("test", "before"):
            continue
        n = len(v["age"])
        on = [int((np.array(v[a]) + r["before"][a][:n] > 0.5).sum()) for a in ("smile", "glasses")]
        same = np.array(v["same"])
        print(f"{k:22s} {on[0]:3d}/{n} {on[1]:3d}/{n} {np.mean(v['age']):6.1f}세  {same.mean():.2f} {(same < 0.42).sum():3d}장")
