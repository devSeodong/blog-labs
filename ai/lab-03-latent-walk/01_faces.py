"""얼굴 2,400장을 만들어 256픽셀로 줄여 저장합니다. 실행: python 01_faces.py <stylegan2_generator_ffhq.h5>  → faces.npz (CPU로 40분쯤, jemalloc을 쓰면 10분쯤)
앞의 2,000장은 방향을 찾는 데, 뒤의 400장은 시험에 씁니다."""
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F

from face_model import Face

N, PSI = 2400, 0.7                                                # PSI: 평균 얼굴 쪽으로 30% 당겨 무너진 얼굴을 줄입니다


def small(x):
    return (F.interpolate(x, size=256, mode="area") * 255).round().byte().permute(0, 2, 3, 1).numpy()


if __name__ == "__main__":
    g = Face(sys.argv[1])
    z = torch.randn(N, 512, generator=torch.Generator().manual_seed(2026))
    w = g.mean + PSI * (g.to_w(z) - g.mean)
    out = []
    for i in range(0, N, 8):
        out.append(small(g.draw(w[i:i + 8])))
        if i % 80 == 72:
            print(i + 8, flush=True)
            np.save("faces_part.npy", np.concatenate(out))         # 중간 확인용
    np.savez("faces.npz", z=z.numpy(), w=w.numpy(), img=np.concatenate(out))
    os.remove("faces_part.npy")
