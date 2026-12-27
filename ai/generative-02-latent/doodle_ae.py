"""고양이 낙서(28x28 = 숫자 784개)를 숫자 몇 개로 줄였다가 되돌리는 작은 오토인코더와 VAE."""
import json
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


def load(path="cat.npy"):
    """낙서를 0(흰 종이)~1(검은 선)로 바꿉니다."""
    return torch.from_numpy(np.load(path).astype("float32") / 255)


class AE(nn.Module):
    """784 → 256 → k → 256 → 784. vae=True면 숫자 k개 대신 평균과 퍼진 정도를 k개씩 내놓습니다."""

    def __init__(self, k, vae=False, h=256):
        super().__init__()
        self.k, self.vae = k, vae
        self.enc = nn.Sequential(nn.Linear(784, h), nn.ReLU(), nn.Linear(h, h), nn.ReLU(), nn.Linear(h, 2 * k if vae else k))
        self.dec = nn.Sequential(nn.Linear(k, h), nn.ReLU(), nn.Linear(h, h), nn.ReLU(), nn.Linear(h, 784))

    def encode(self, x):
        z = self.enc(x)
        return z[:, :self.k]                      # VAE도 그림을 만들 때는 평균만 씁니다

    def decode(self, z):
        return torch.sigmoid(self.dec(z))

    def loss(self, x):
        z = self.enc(x)
        kl = 0.
        if self.vae:
            mu, lv = z.chunk(2, 1)
            z = mu + (0.5 * lv).exp() * torch.randn_like(mu)                    # 한 점이 아니라 둘레에서 뽑기
            kl = 0.5 * (mu ** 2 + lv.exp() - 1 - lv).sum(1).mean()              # 0 근처에 모이게 하는 벌점
        rec = F.binary_cross_entropy_with_logits(self.dec(z), x, reduction="none").sum(1).mean()
        return rec + kl


def train(model, data, steps=8000, bs=256, lr=1e-3, seed=0):
    torch.manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2 * lr, total_steps=steps)
    for _ in range(steps):
        l = model.loss(data[torch.randint(len(data), (bs,))])
        opt.zero_grad(); l.backward(); opt.step(); sch.step()
    return l.item()


def judge_model(cats, others="others.npz", seed=0):
    """고양이와 다른 낙서 9종을 구별하는 채점 모델. ①편과 같은 구조입니다."""
    torch.manual_seed(seed)
    oth = {k: torch.from_numpy(v.astype("float32") / 255) for k, v in np.load(others).items()}
    sets = [cats[:10000]] + [v[:10000] for v in oth.values()]
    X = torch.cat(sets); Y = torch.cat([torch.full((len(v),), i) for i, v in enumerate(sets)])
    p = torch.randperm(len(X)); X, Y = X[p].view(-1, 1, 28, 28), Y[p]
    clf = nn.Sequential(nn.Conv2d(1, 16, 3, 2, 1), nn.ReLU(), nn.Conv2d(16, 32, 3, 2, 1), nn.ReLU(), nn.Conv2d(32, 64, 3, 2, 1), nn.ReLU(), nn.Flatten(), nn.Linear(1024, 128), nn.ReLU(), nn.Linear(128, len(sets)))
    opt = torch.optim.Adam(clf.parameters(), 2e-3); cut = len(X) - 5000
    for _ in range(4):
        for i in range(0, cut, 256):
            l = F.cross_entropy(clf(X[i:i + 256]), Y[i:i + 256]); opt.zero_grad(); l.backward(); opt.step()
    clf.eval()

    @torch.no_grad()
    def cat_ratio(x):
        return round((clf(x.view(-1, 1, 28, 28)).argmax(1) == 0).float().mean().item() * 100, 1)
    return cat_ratio, oth
