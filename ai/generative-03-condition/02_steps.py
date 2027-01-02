"""그리는 도중에 낱말을 바꾸고, 단계 수와 샘플러를 바꿔 그립니다. 결과: out/*.png, results/steps.json"""
import json, time
import numpy as np
import sd
from color import share
from diffusers import DDIMScheduler, DDPMScheduler, EulerAncestralDiscreteScheduler

P, N = "a photo of a {} hoodie hanging on a wall", 20; R = {"prompt": P}


def go(name, *a, **k):
    t = time.time(); im = sd.decode(sd.draw(*a, **k)); im.save(sd.OUT / f"{name}.png")
    R[name] = {"red": share(im, "red"), "blue": share(im, "blue"), "sec": round(time.time() - t, 1)}
    print(name, R[name], flush=True); json.dump(R, open("results/steps.json", "w"), ensure_ascii=False, indent=1); return np.asarray(im).astype(float)


for s in (1, 2, 3):                                                     # k단계까지 red, 그다음부터 blue
    for k in (0, 1, 2, 3, 4, 6, 8, 10, 14, 20): go(f"swap_{k:02d}_s{s}", lambda i, k=k: P.format("red" if i < k else "blue"), s)
for s in (1, 2):                                                        # 단계 수: 50단계 그림과 픽셀 값 차이
    ref = go(f"n_dpm_50_s{s}", P.format("blue"), s, steps=50)
    for n in (1, 2, 4, 8, 12, 20, 30):
        a = go(f"n_dpm_{n:02d}_s{s}", P.format("blue"), s, steps=n); R[f"n_dpm_{n:02d}_s{s}"]["diff"] = round(float(np.abs(a - ref).mean()), 1)
for name, C in (("ddim", DDIMScheduler), ("eulera", EulerAncestralDiscreteScheduler)):   # 샘플러
    for n in (8, 20, 50):
        sd.torch.manual_seed(0); go(f"n_{name}_{n:02d}_s1", P.format("blue"), 1, steps=n, sch=C.from_pretrained(sd.ID, subfolder="scheduler"))
json.dump(R, open("results/steps.json", "w"), ensure_ascii=False, indent=1)
