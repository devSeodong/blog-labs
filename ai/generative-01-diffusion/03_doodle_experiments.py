"""학습한 낙서 모델(doodle.pt)로 하는 실험. 결과는 results/doodle_results.json, 그림 원자료는 doodle_images.npz"""
import json, os
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from doodle_model import UNet, T, abar, load_cats, sample

torch.manual_seed(0)
ck = torch.load("doodle.pt", weights_only=False)
net = UNet(); net.load_state_dict(ck["ema"]); net.eval()
cats = load_cats(); train, test = cats[:100000], cats[100000:]
oth = {k: torch.from_numpy(np.pad(v.reshape(-1, 1, 28, 28).astype("float32") / 127.5 - 1, ((0, 0), (0, 0), (2, 2), (2, 2)), constant_values=-1)) for k, v in np.load("others.npz").items()}
R, I = {}, {}
N = 200

# 채점 모델: 고양이와 다른 낙서 9종을 구별하는 작은 CNN
names = ["cat"] + list(oth)
X = torch.cat([test[:10000]] + [v[:10000] for v in oth.values()])
Y = torch.cat([torch.full((min(10000, len(v)),), i) for i, v in enumerate([test[:10000]] + list(oth.values()))])
p = torch.randperm(len(X)); X, Y = X[p], Y[p]
clf = nn.Sequential(nn.Conv2d(1, 16, 3, 2, 1), nn.ReLU(), nn.Conv2d(16, 32, 3, 2, 1), nn.ReLU(), nn.Conv2d(32, 64, 3, 2, 1), nn.ReLU(), nn.Flatten(), nn.Linear(1024, 128), nn.ReLU(), nn.Linear(128, len(names)))
opt = torch.optim.Adam(clf.parameters(), 2e-3)
cut = len(X) - 5000
for ep in range(4):
    for i in range(0, cut, 256):
        l = F.cross_entropy(clf(X[i:i + 256]), Y[i:i + 256]); opt.zero_grad(); l.backward(); opt.step()
clf.eval()
with torch.no_grad():
    pr = clf(X[cut:]).argmax(1)
R["judge_acc"] = (pr == Y[cut:]).float().mean().item()
R["judge_real_cat"] = (pr[Y[cut:] == 0] == 0).float().mean().item()


@torch.no_grad()
def judge(x):
    return round((clf(x).argmax(1) == 0).float().mean().item() * 100, 1)


# 1. 같은 노이즈에서 단계 수만 바꾸기
R["steps"], I["steps"] = {}, []
for n in (1, 3, 5, 10, 20, 50, 100):
    x = sample(net, N, steps=n, seed=7)
    R["steps"][n] = judge(x); I["steps"].append(x[:8].numpy()); print("단계", n, R["steps"][n], flush=True)

# 완성 예상 그림이 낙서 10만 장의 평균과 얼마나 닮았나 (그림마다 상관계수를 재서 평균)
mean = train.mean(0); I["mean"] = mean.numpy()
corr = lambda x: float(np.mean([np.corrcoef(v.flatten(), mean.flatten())[0, 1] for v in x]))
keep = []; sample(net, N, steps=50, seed=11, keep=keep)
R["pred_vs_mean"] = {k[0] + 1: round(corr(k[2]), 3) for k in keep}
R["human_vs_mean"] = round(corr(test[:N]), 3)

# 2. 만드는 과정: 지금 그림(xt)과 완성 예상 그림(x0)
# (위에서 seed=11로 만든 200장 중 앞의 16장)
keep = [(k[0], k[1][:16], k[2][:16]) for k in keep]
I["proc_t"], I["proc_xt"], I["proc_x0"] = np.array([k[0] for k in keep]), np.stack([k[1].numpy() for k in keep]), np.stack([k[2].numpy() for k in keep])

# 3. 다른 그림을 망가뜨린 뒤 고양이만 배운 모델로 되돌리기
R["back"] = {}
for name in ("cat", "house", "apple"):
    src = (test if name == "cat" else oth[name])[-N:]
    for t in (200, 400, 600, 700, 800, 900, 999):
        g = torch.Generator().manual_seed(3)
        e = torch.randn(src.shape, generator=g)
        xt = abar[t].sqrt() * src + (1 - abar[t]).sqrt() * e
        y = sample(net, x=xt, start=t, steps=max(5, t // 20), seed=5, ddpm=True)
        diff = ((y - src).abs().mean() * 127.5).item()
        R["back"][f"{name}-{t}"] = {"cat%": judge(y), "diff": round(diff, 1)}
        I[f"back_{name}_{t}"] = np.stack([src[:8].numpy(), xt[:8].numpy(), y[:8].numpy()])
    R["back"][f"{name}-원본"] = {"cat%": judge(src)}
    print(name, {k: v for k, v in R["back"].items() if k.startswith(name)}, flush=True)

# 4. 외운 그림을 꺼낸 것인지: 만든 그림과 가장 가까운 학습 그림
gen = sample(net, 100, steps=100, seed=21)
A = train.flatten(1)
def nearest(q):
    d = torch.cdist(q.flatten(1), A); v, i = d.min(1); return v, i
gv, gi = nearest(gen); hv, hi = nearest(test[:100])
R["nn_gen_median"], R["nn_human_median"], R["nn_gen_min"], R["nn_human_min"] = gv.median().item(), hv.median().item(), gv.min().item(), hv.min().item()
o = gv.argsort()[:8]
I["nn_gen"], I["nn_src"] = gen[o].numpy(), train[gi[o]].numpy()
I["samples"] = gen[:64].numpy()

I["snap"] = np.stack([v.numpy() for v in ck["snap"].values()]); R["snap_steps"] = list(ck["snap"])
L = np.array(ck["loss"]); R["loss"] = {int(k): round(float(L[max(0, k - 50):k + 50].mean()), 4) for k in (50, 200, 500, 1000, 2000, 3000, len(L) - 51)}
R["loss_first"] = float(L[0]); R["train_sec"] = ck["sec"]; R["params"] = sum(q.numel() for q in net.parameters())
os.makedirs("results", exist_ok=True)
np.savez_compressed("doodle_images.npz", **I)
json.dump(R, open("results/doodle_results.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False, indent=1))
