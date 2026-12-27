"""잠재 숫자 k개를 보고 섞인 노이즈를 맞히는 작은 모델"""
import math
import torch
import torch.nn as nn


class Denoiser(nn.Module):
    def __init__(self, k, h=512):
        super().__init__()
        self.i = nn.Linear(k + 64, h)
        self.b = nn.ModuleList([nn.Sequential(nn.LayerNorm(h + 64), nn.Linear(h + 64, h), nn.SiLU(), nn.Linear(h, h)) for _ in range(4)])
        self.o = nn.Linear(h, k)

    def forward(self, x, t):
        a = t[:, None].float() * torch.exp(-math.log(10000) * torch.arange(32) / 32)[None]
        e = torch.cat([a.sin(), a.cos()], 1)
        h = self.i(torch.cat([x, e], 1))
        for b in self.b:
            h = h + b(torch.cat([h, e], 1))
        return self.o(h)
