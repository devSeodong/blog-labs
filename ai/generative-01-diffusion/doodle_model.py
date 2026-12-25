"""고양이 낙서(28x28)를 만드는 작은 확산 모델. 구조와 노이즈 계산만 모아 둔 파일입니다."""
import math
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

T = 1000                                            # 노이즈를 섞는 단계 수
beta = torch.linspace(1e-4, 0.02, T)                # 단계마다 섞는 노이즈의 양 (DDPM 논문과 같은 값)
abar = torch.cumprod(1 - beta, 0)                   # t단계까지 갔을 때 원본이 남아 있는 비율(제곱값)


def load_cats(path="cat.npy"):
    """사람이 그린 고양이 낙서. 0~255를 -1~1로 바꾸고 32x32로 여백을 붙입니다."""
    a = np.load(path).reshape(-1, 1, 28, 28).astype("float32") / 127.5 - 1
    return torch.from_numpy(np.pad(a, ((0, 0), (0, 0), (2, 2), (2, 2)), constant_values=-1))


def add_noise(x0, t, eps):
    """원본에서 t단계까지 한 번에 건너뛰기"""
    a = abar[t].view(-1, 1, 1, 1)
    return a.sqrt() * x0 + (1 - a).sqrt() * eps


class Block(nn.Module):
    def __init__(self, i, o, temb):
        super().__init__()
        self.n1, self.c1 = nn.GroupNorm(8, i), nn.Conv2d(i, o, 3, padding=1)
        self.n2, self.c2 = nn.GroupNorm(8, o), nn.Conv2d(o, o, 3, padding=1)
        self.t = nn.Linear(temb, o)
        self.skip = nn.Conv2d(i, o, 1) if i != o else nn.Identity()

    def forward(self, x, t):
        h = self.c1(F.silu(self.n1(x))) + self.t(t)[:, :, None, None]
        return self.skip(x) + self.c2(F.silu(self.n2(h)))


class Attn(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.n, self.qkv, self.o = nn.GroupNorm(8, c), nn.Conv2d(c, 3 * c, 1), nn.Conv2d(c, c, 1)

    def forward(self, x):
        b, c, h, w = x.shape
        q, k, v = self.qkv(self.n(x)).view(b, 3, c, h * w).transpose(2, 3).unbind(1)
        return x + self.o(F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(b, c, h, w))


class UNet(nn.Module):
    """32 → 16 → 8 → 4로 줄였다가 다시 키우는 U자 모양 신경망. 입력과 출력의 크기가 같습니다."""

    def __init__(self, c=32):
        super().__init__()
        self.c, e = c, 4 * c
        self.temb = nn.Sequential(nn.Linear(c, e), nn.SiLU(), nn.Linear(e, e), nn.SiLU())
        self.inp = nn.Conv2d(1, c, 3, padding=1)
        ch = [c, 2 * c, 2 * c, 4 * c]
        self.down, self.ds = nn.ModuleList(), nn.ModuleList()
        i = c
        for k, o in enumerate(ch):
            self.down.append(Block(i, o, e))
            self.ds.append(nn.Conv2d(o, o, 3, stride=2, padding=1) if k < 3 else nn.Identity())
            i = o
        self.mid, self.attn, self.mid2 = Block(i, i, e), Attn(i), Block(i, i, e)
        self.up = nn.ModuleList()
        for o in reversed(ch):
            self.up.append(Block(i + o, o, e))
            i = o
        self.out = nn.Sequential(nn.GroupNorm(8, c), nn.SiLU(), nn.Conv2d(c, 1, 3, padding=1))
        nn.init.zeros_(self.out[-1].weight)

    def forward(self, x, t):
        f = torch.exp(-math.log(10000) * torch.arange(self.c // 2) / (self.c // 2))
        a = t[:, None].float() * f[None]
        e = self.temb(torch.cat([a.sin(), a.cos()], 1))
        h, hs = self.inp(x), []
        for k, (b, d) in enumerate(zip(self.down, self.ds)):
            h = b(h, e)
            hs.append(h)
            h = d(h)
        h = self.mid2(self.attn(self.mid(h, e)), e)
        for k, b in enumerate(self.up):
            if k:
                h = F.interpolate(h, scale_factor=2)
            h = b(torch.cat([h, hs.pop()], 1), e)
        return self.out(h)


@torch.no_grad()
def sample(model, n=None, steps=100, seed=0, x=None, start=T - 1, ddpm=False, keep=None):
    """노이즈에서 그림 만들기. ddpm=False면 노이즈를 새로 섞지 않는 DDIM 방식입니다.
    keep에 리스트를 주면 단계마다 (t, 지금 그림, 완성 예상 그림)을 담습니다."""
    g = torch.Generator().manual_seed(seed)
    if x is None:
        x = torch.randn(n, 1, 32, 32, generator=g)
    ts = torch.linspace(start, 0, steps).round().long().tolist() if steps > 1 else [start]
    for i, t in enumerate(ts):
        eps = model(x, torch.full((len(x),), t))
        x0 = ((x - (1 - abar[t]).sqrt() * eps) / abar[t].sqrt()).clamp(-1, 1)
        if keep is not None:
            keep.append((t, x.clone(), x0.clone()))
        if i == len(ts) - 1:
            return x0
        ab, ap = abar[t], abar[ts[i + 1]]
        eps = (x - ab.sqrt() * x0) / (1 - ab).sqrt()
        sig = ((1 - ap) / (1 - ab) * (1 - ab / ap)).sqrt() if ddpm else torch.tensor(0.)
        x = ap.sqrt() * x0 + (1 - ap - sig ** 2).clamp(min=0).sqrt() * eps
        if ddpm:
            x = x + sig * torch.randn(x.shape, generator=g)
