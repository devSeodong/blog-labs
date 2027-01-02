"""공개된 StyleGAN2(FFHQ, 1024픽셀) 얼굴 생성 모델을 파이토치로 실행합니다. 학습은 하지 않고, 이미 학습된 숫자를 읽기만 합니다."""
import math

import h5py
import torch
import torch.nn.functional as F

K = torch.outer(torch.tensor([1., 3., 3., 1.]), torch.tensor([1., 3., 3., 1.])) / 16     # 크기를 두 배로 키울 때 쓰는 흐림 필터
SQRT2 = math.sqrt(2)
B16 = torch.bfloat16


def blur(x, pad):
    c = x.shape[1]
    return F.conv2d(F.pad(x, pad), K.to(x.dtype).expand(c, 1, 4, 4), groups=c)


def grow(x):
    """그림의 가로세로를 두 배로 키웁니다."""
    y = x.new_zeros(*x.shape[:2], x.shape[2] * 2, x.shape[3] * 2)
    y[:, :, ::2, ::2] = x
    return blur(y, (2, 1, 2, 1))


class Face:
    def __init__(self, path):
        self.p = {}
        with h5py.File(path) as f:
            f.visititems(lambda n, o: self.p.update({n.replace("synthesis_network/", ""): torch.tensor(o[()])}) if isinstance(o, h5py.Dataset) else None)
        self.mean = self.p["mapping_network/w_avg"]
        for k in self.p:                                          # 그림 계산은 16비트로 합니다. 픽셀 차이는 평균 0.3% 이하이고 CPU에서 두 배 빨랐습니다
            if "noise" in k or "const" in k:
                self.p[k] = self.p[k].to(B16)

    def to_w(self, z):
        """무작위 숫자 512개(z)를 얼굴의 설계도에 해당하는 숫자 512개(w)로 바꿉니다."""
        x = z / z.pow(2).mean(1, keepdim=True).add(1e-8).sqrt()
        for i in range(8):
            x = x @ self.p[f"mapping_network/fc{i}/weight"] * 0.01 / math.sqrt(512) + self.p[f"mapping_network/fc{i}/bias"] * 0.01
            x = F.leaky_relu(x, 0.2) * SQRT2
        return x

    def conv(self, x, w, name, up=False, demod=True):
        W = self.p[f"{name}/conv/weight"].permute(3, 2, 0, 1)     # (나가는 채널, 들어오는 채널, 세로, 가로)
        k = W.shape[-1]
        s = w @ self.p[f"{name}/affine/weight"] / math.sqrt(512) + self.p[f"{name}/affine/bias"] + 1
        W = W / math.sqrt(W.shape[1] * k * k)
        V = W.to(x.dtype)
        x = x * s[:, :, None, None].to(x.dtype)                               # 필터 대신 그림 쪽에 곱해도 결과가 같고, 여러 장을 한꺼번에 계산할 수 있습니다
        x = blur(F.conv_transpose2d(x, V.flip(2, 3).transpose(0, 1), stride=2), (1, 1, 1, 1)) if up else F.conv2d(x, V, padding=k // 2)
        if demod:
            x = x * (s.pow(2) @ W.pow(2).sum((2, 3)).T).add(1e-8).rsqrt()[:, :, None, None].to(x.dtype)
        return x

    def layer(self, x, w, name, up=False):
        x = self.conv(x, w, name, up)
        x = x + self.p[f"{name}/noise_strength"] * self.p[f"{name}/noise_const"].permute(0, 3, 1, 2)     # 머리카락 결 같은 잔무늬. 늘 같은 값을 씁니다
        return F.leaky_relu(x + self.p[f"{name}/conv/bias"].to(x.dtype).view(1, -1, 1, 1), 0.2) * SQRT2

    @torch.no_grad()
    def draw(self, w, size=1024):
        """w: (장수, 512), 층마다 다르게 주려면 (장수, 18, 512). 결과: 0~1 사이의 (장수, 3, size, size)"""
        if w.dim() == 2:
            w = w[:, None].expand(-1, 18, -1)
        x = self.p["const"].permute(0, 3, 1, 2).expand(len(w), -1, -1, -1)
        rgb = n = 0
        for r in range(2, int(math.log2(size)) + 1):
            b = f"block_{2 ** r}x{2 ** r}"
            for j in range(1 if r == 2 else 2):
                x = self.layer(x, w[:, n], f"{b}/layer{j}", up=r > 2 and j == 0)
                n += 1
            new = self.conv(x, w[:, n], f"{b}/torgb", demod=False).float() + self.p[f"{b}/torgb/conv/bias"].view(1, -1, 1, 1)
            rgb = new if r == 2 else grow(rgb) + new
        return (rgb / 2 + 0.5).clamp(0, 1)
