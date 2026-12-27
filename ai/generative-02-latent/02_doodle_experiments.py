"""학습한 낙서 모델로 하는 실험. 결과는 results/doodle.json, 그림 원자료는 doodle.npz
python 02_doodle_experiments.py"""
import json, os, time
import numpy as np
import torch
import torch.nn.functional as F
from doodle_ae import AE, load, judge_model
from denoiser import Denoiser

torch.manual_seed(0)
cats = load(); trainset, test = cats[:100000], cats[100000:]
judge, oth = judge_model(test); N = 200; q = test[-N:]            # 채점 모델 학습에 쓰지 않은 사람 낙서 200장
R, I = {"human": judge(test[-2000:]), "size": {}}, {"orig": q[:16].numpy()}


def get(name, k):
    m = AE(k, name == "vae"); m.load_state_dict(torch.load(f"models/{name}{k}.pt")["model"]); return m.eval()


err = lambda a, b: round(((a - b) ** 2).mean().item() ** .5 * 255, 1)
with torch.no_grad():
    # 1. 숫자를 몇 개까지 줄여도 되나. 견줄 대상은 그냥 작게 줄인 그림
    for k in (4, 16, 64):
        m = get("ae", k); y = m.decode(m.encode(q)); s = int(k ** .5)
        sm = F.interpolate(F.adaptive_avg_pool2d(q.view(-1, 1, 28, 28), s), size=28, mode="bilinear").flatten(1)
        R["size"][k] = {"ae": judge(y), "ae_err": err(y, q), "small": judge(sm), "small_err": err(sm, q)}
        I[f"ae{k}"], I[f"small{k}"] = y[:16].numpy(), sm[:16].numpy()
        print(k, R["size"][k], flush=True)
    # 2. 아무 숫자나 넣기: AE와 VAE (AE에는 실제 숫자들의 평균과 퍼진 정도에 맞춘 무작위 숫자를 넣음)
    g = torch.Generator().manual_seed(0); e = torch.randn(N, 16, generator=g)
    for name in ("ae", "vae"):
        m = get(name, 16); z = m.encode(trainset[:20000]); y = m.decode(e if name == "vae" else z.mean(0) + z.std(0) * e)
        R[f"random_{name}"] = judge(y); I[f"random_{name}"] = y[:16].numpy()
        a, b = m.encode(q[:100]), m.encode(q[100:]); mid = m.decode((a + b) / 2)
        R[f"mid_{name}"] = judge(mid); I[f"walk_{name}"] = torch.stack([m.decode(a[:4] * (1 - w) + b[:4] * w) for w in torch.linspace(0, 1, 7)], 1).numpy()
        rec = m.decode(m.encode(q)); R[f"rec_{name}"], R[f"rec_{name}_err"] = judge(rec), err(rec, q); I[f"rec_{name}"] = rec[:16].numpy()
        print(name, R[f"random_{name}"], R[f"mid_{name}"], R[f"rec_{name}"], flush=True)
    I["walk_px"] = torch.stack([q[:4] * (1 - w) + q[100:104] * w for w in torch.linspace(0, 1, 7)], 1).numpy()
    R["mid_px"] = judge((q[:100] + q[100:]) / 2)
    # 3. 고양이만 배운 모델에 다른 그림을 넣기
    m = get("ae", 16)
    for n in ("house", "clock", "fish"):
        x = oth[n][-8:]; I[f"other_{n}"] = np.stack([x.numpy(), m.decode(m.encode(x)).numpy()])

# 4. 잠재 공간에서 확산: 숫자 64개만 보고 노이즈를 맞히는 작은 모델 (①편의 픽셀 모델은 1,024개를 봄)
T = 1000; abar = torch.cumprod(1 - torch.linspace(1e-4, .02, T), 0)

for name, k in (("ae", 64), ("vae", 32)):
    torch.manual_seed(0); ae = get(name, k); t0 = time.time()
    with torch.no_grad(): Z = ae.encode(trainset)
    mu, sd = Z.mean(0), Z.std(0); Z = (Z - mu) / sd
    net, STEPS = Denoiser(k), 6000; ema = {n: p.clone() for n, p in net.state_dict().items()}
    opt = torch.optim.Adam(net.parameters(), 1e-3); sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, STEPS)
    for _ in range(STEPS):
        x = Z[torch.randint(len(Z), (512,))]; t = torch.randint(T, (512,)); ep = torch.randn_like(x); a = abar[t][:, None]
        l = F.mse_loss(net(a.sqrt() * x + (1 - a).sqrt() * ep, t.float()), ep); opt.zero_grad(); l.backward(); opt.step(); sch.step()
        for n, p in net.state_dict().items(): ema[n].lerp_(p, .005)
    sec = time.time() - t0; net.load_state_dict(ema)
    with torch.no_grad():
        x = torch.randn(N, k); t1 = time.time(); ts = torch.linspace(T - 1, 0, 50).round().long().tolist()
        for i, t in enumerate(ts):
            ep = net(x, torch.full((N,), float(t))); x0 = ((x - (1 - abar[t]).sqrt() * ep) / abar[t].sqrt()).clamp(-4, 4)
            if i < 49: x = abar[ts[i + 1]].sqrt() * x0 + (1 - abar[ts[i + 1]]).sqrt() * ep
        y = ae.decode(x0 * sd + mu); s = time.time() - t1; r = ae.decode(torch.randn(N, k) * sd + mu)
    R[f"ldm_{name}{k}"] = {"cat%": judge(y), "no_diffusion": judge(r), "train_sec": round(sec), "sample200_sec": round(s, 2), "params": sum(p.numel() for p in net.parameters()), "ae_params": sum(p.numel() for p in ae.parameters())}
    I[f"ldm_{name}{k}"], I[f"nodiff_{name}{k}"] = y[:16].numpy(), r[:16].numpy(); print(name, k, R[f"ldm_{name}{k}"], flush=True)
os.makedirs("results", exist_ok=True)
json.dump(R, open("results/doodle.json", "w"), ensure_ascii=False, indent=1); np.savez_compressed("doodle.npz", **I)
