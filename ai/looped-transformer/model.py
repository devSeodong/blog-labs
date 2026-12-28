"""세 실험이 함께 쓰는 모델. 같은 층을 여러 번 쓰는지(looped), 층을 새로 쌓는지(stacked)만 다릅니다."""
import torch
from torch import nn
from torch.nn import functional as F


class Layer(nn.Module):
    """흔히 쓰는 트랜스포머 층 하나 (어텐션 + MLP, 앞쪽 정규화)"""

    def __init__(self, dim, heads, causal):
        super().__init__()
        self.heads, self.causal = heads, causal
        self.norm1, self.norm2 = nn.LayerNorm(dim), nn.LayerNorm(dim)
        self.qkv = nn.Linear(dim, dim * 3, bias=False)
        self.out = nn.Linear(dim, dim, bias=False)
        self.mlp = nn.Sequential(nn.Linear(dim, dim * 4), nn.GELU(), nn.Linear(dim * 4, dim))

    def forward(self, h):
        b, n, d = h.shape
        q, k, v = self.qkv(self.norm1(h)).view(b, n, 3, self.heads, d // self.heads).permute(2, 0, 3, 1, 4)
        a = F.scaled_dot_product_attention(q, k, v, is_causal=self.causal)
        h = h + self.out(a.transpose(1, 2).reshape(b, n, d))
        return h + self.mlp(self.norm2(h))


class Core(nn.Module):
    """layers개의 층을 loops번 반복합니다. loops=1이면 보통 트랜스포머입니다.

    gated=True이면 바퀴마다 처음 입력에서 다시 출발하고, 앞 바퀴의 결과는 게이트를 곱해 더합니다.
    게이트는 0에서 시작하므로 학습 전에는 한 바퀴만 도는 모델과 똑같이 동작합니다.
    """

    def __init__(self, dim, heads, layers, loops=1, causal=False, gated=False):
        super().__init__()
        self.layers = nn.ModuleList(Layer(dim, heads, causal) for _ in range(layers))
        self.loops, self.norm = loops, nn.LayerNorm(dim)
        self.gate = nn.Parameter(torch.zeros(dim)) if gated else None

    def forward(self, x, loops=None, every=False):
        h, seen = x, []
        for r in range(loops or self.loops):
            if r:
                # 두 바퀴째부터 처음 입력을 다시 더해 줍니다 (입력 주입)
                h = h + x if self.gate is None else x + self.gate * h
            for layer in self.layers:
                h = layer(h)
            seen.append(h)
        return [self.norm(s) for s in seen] if every else self.norm(h)


def count(module):
    return sum(p.numel() for p in module.parameters())
