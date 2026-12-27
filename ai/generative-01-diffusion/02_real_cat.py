"""구글이 공개한 고양이 사진 확산 모델(ddpm-ema-cat-256)로 하는 실험.
python 02_real_cat.py chelsea.png out"""
import json, sys, time, pathlib
import numpy as np
import torch
from PIL import Image
from diffusers import UNet2DModel

SRC, OUT = sys.argv[1], pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
net = UNet2DModel.from_pretrained("google/ddpm-ema-cat-256").to(dev).eval()
T = 1000
abar = torch.cumprod(1 - torch.linspace(1e-4, 0.02, T), 0)
info = {"device": dev, "params": sum(p.numel() for p in net.parameters())}


def save(x, name):
    a = ((x[0].permute(1, 2, 0).cpu().clamp(-1, 1) + 1) * 127.5).round().byte().numpy()
    Image.fromarray(a).save(OUT / name)


@torch.no_grad()
def run(x, start=T - 1, steps=100, eta=0.0, g=None, keep=None):
    ts = np.linspace(start, 0, steps).round().astype(int).tolist() if steps > 1 else [start]
    x = x.to(dev)
    for i, t in enumerate(ts):
        ab = abar[t].item()
        eps = net(x, t).sample
        x0 = ((x - (1 - ab) ** .5 * eps) / ab ** .5).clamp(-1, 1)
        if keep is not None and i in keep:
            save(x / max(1, x.abs().max().item() / 3), f"{keep[i]}_xt_{t:03d}.png")
            save(x0, f"{keep[i]}_x0_{t:03d}.png")
        if i == len(ts) - 1:
            return x0
        ap = abar[ts[i + 1]].item()
        eps = (x - ab ** .5 * x0) / (1 - ab) ** .5
        sig = eta * ((1 - ap) / (1 - ab) * (1 - ab / ap)) ** .5
        x = ap ** .5 * x0 + max(0, 1 - ap - sig ** 2) ** .5 * eps
        if eta:
            x = x + sig * torch.randn(x.shape, generator=g).to(dev)


def noise(seed):
    g = torch.Generator().manual_seed(seed)
    return torch.randn(1, 3, 256, 256, generator=g), g


# A. 씨앗만 바꿔 고양이 12장
t0 = time.time()
for s in range(12):
    x, g = noise(s)
    save(run(x, steps=100, eta=1.0, g=g), f"A_seed{s:02d}.png")
info["A_sec_per_image"] = (time.time() - t0) / 12
print("A", info, flush=True)

# B. 만드는 과정 (노이즈를 새로 섞지 않는 방식, 100단계 중 11번을 저장)
for s in (0, 1, 2, 3):
    x, _ = noise(s)
    save(run(x, steps=100, keep={i: f"B_seed{s}_{i:02d}" for i in (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 99)}), f"B_seed{s}_final.png")
print("B", flush=True)

# C. 같은 노이즈, 단계 수만 바꾸기
info["C_sec"] = {}
for s in (0, 1, 2, 3):
    for n in (1, 2, 5, 10, 25, 50, 250):
        x, _ = noise(s); t0 = time.time()
        save(run(x, steps=n), f"C_seed{s}_steps{n:03d}.png")
        info["C_sec"][f"{s}-{n}"] = round(time.time() - t0, 1)
print("C", flush=True)

# D. 실제 고양이 사진을 t단계까지 망가뜨렸다가 되돌리기
im = Image.open(SRC).convert("RGB")
c = im.crop((50, 0, 350, 300)).resize((256, 256), Image.LANCZOS); c.save(OUT / "D_original.png")
x0 = torch.from_numpy(np.array(c)).float().permute(2, 0, 1)[None] / 127.5 - 1
info["D_absdiff"] = {}
for t in (100, 200, 300, 400, 500, 600, 700, 800, 999):
    for s in (0, 1, 2):
        e, g = noise(100 + s)
        xt = abar[t].sqrt() * x0 + (1 - abar[t]).sqrt() * e
        if s == 0:
            save(xt, f"D_t{t:03d}_noisy.png")
        y = run(xt, start=t, steps=max(10, t // 8), eta=1.0, g=g).cpu()
        save(y, f"D_t{t:03d}_back{s}.png")
        info["D_absdiff"][f"{t}-{s}"] = round(((y - x0).abs().mean() * 127.5).item(), 1)
print("D", flush=True)
json.dump(info, open(OUT / "real.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False))
