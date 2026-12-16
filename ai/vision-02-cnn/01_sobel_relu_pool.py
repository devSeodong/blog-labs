import numpy as np
from PIL import Image

g = np.array(Image.open("chelsea.png").convert("L")).astype(float)   # (300, 451) 흑백

def conv2d(img, k):
    """3x3 필터를 한 칸씩 밀며 곱하고 더하기 (패딩 없음)"""
    H, W = img.shape
    out = np.zeros((H - 2, W - 2))
    for dy in range(3):
        for dx in range(3):
            out += k[dy, dx] * img[dy:dy + H - 2, dx:dx + W - 2]
    return out

sobel_x = np.array([[-1, 0, 1],
                    [-2, 0, 2],
                    [-1, 0, 1]])
fmap = conv2d(g, sobel_x)
print("입력:", g.shape, "→ 특징 맵:", fmap.shape)
print("눈동자 경계 (y=105, x=164):", fmap[104, 163])
print("이마 털     (y=60,  x=230):", fmap[59, 229])

relu = np.maximum(fmap, 0)                                 # 음수는 0으로
pool = relu[:298, :448].reshape(149, 2, 224, 2).max(axis=(1, 3))   # 2x2 최대 풀링
print("ReLU 후 0이 된 칸:", f"{(relu == 0).mean():.1%}", "| 풀링 후:", pool.shape)
