"""글 속 조작 상자에 넣은 숫자 읽기 AI를 학습시키고, 정수로 줄인 가중치를 digit.json에 저장합니다."""
import base64, gzip, json
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F
from torch.hub import download_url_to_file
from pathlib import Path

URL = "https://storage.googleapis.com/cvdf-datasets/mnist/"
Path("mnist").mkdir(exist_ok=True)


def read(name, skip, shape):
    f = Path("mnist") / name
    if not f.exists():
        download_url_to_file(URL + name, str(f), progress=False)
    return torch.from_numpy(np.frombuffer(gzip.open(f).read(), np.uint8, offset=skip).reshape(shape).copy())


X, Y = read("train-images-idx3-ubyte.gz", 16, (-1, 784)) / 255, read("train-labels-idx1-ubyte.gz", 8, -1).long()
Xt, Yt = read("t10k-images-idx3-ubyte.gz", 16, (-1, 784)) / 255, read("t10k-labels-idx1-ubyte.gz", 8, -1).long()
torch.manual_seed(3)
model = nn.Sequential(nn.Linear(784, 40), nn.ReLU(), nn.Linear(40, 10))
opt = torch.optim.Adam(model.parameters(), 2e-3)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=12 * 234)


def shake(x):
    """손으로 쓴 숫자도 읽도록 돌리고, 기울이고, 옮기고, 진하게 만듭니다."""
    n = len(x)
    a, s, h = (torch.rand(n) - 0.5) * 0.5, 1 + (torch.rand(n) - 0.5) * 0.3, (torch.rand(n) - 0.5) * 0.3
    t = (torch.rand(n, 2) - 0.5) * 0.2
    m = torch.stack([torch.stack([s * a.cos(), -s * a.sin() + h, t[:, 0]], 1), torch.stack([s * a.sin(), s * a.cos(), t[:, 1]], 1)], 1)
    x = F.grid_sample(x.view(n, 1, 28, 28), F.affine_grid(m, (n, 1, 28, 28), align_corners=False), align_corners=False)
    return (x * (1 + torch.rand(n, 1, 1, 1) * 0.8)).clamp(0, 1).view(n, 784)


for _ in range(12):
    for i in torch.randperm(60000).split(256)[:234]:
        opt.zero_grad()
        F.cross_entropy(model(shake(X[i])), Y[i]).backward()
        opt.step()
        sched.step()

weights = []
with torch.no_grad():
    for p in model.parameters():
        scale = p.abs().max().item() / 127
        q = (p / scale).round()
        p.copy_(q * scale)
        weights.append(dict(s=scale, b=base64.b64encode(q.to(torch.int8).flatten().numpy().tobytes()).decode()))
json.dump(weights, open("digit.json", "w"))

accuracy = lambda z: f"{(model(z).argmax(1) == Yt).float().mean():.1%}"
x = Xt.clone().requires_grad_(True)
grad, = torch.autograd.grad(F.cross_entropy(model(x), Yt), x)
print("원본", accuracy(Xt))
for e in (0.05, 0.1, 0.15, 0.2):
    noise = torch.randint(0, 2, Xt.shape) * 2 - 1
    print(f"세기 {e}: 계산한 노이즈 {accuracy((Xt + e * grad.sign()).clamp(0, 1))}, 무작위 노이즈 {accuracy((Xt + e * noise).clamp(0, 1))}")
