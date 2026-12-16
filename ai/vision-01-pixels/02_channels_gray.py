import numpy as np
from PIL import Image

a = np.array(Image.open("chelsea.png").convert("RGB"))
r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
print("채널별 평균  R:", r.mean().round(1), " G:", g.mean().round(1), " B:", b.mean().round(1))

gray = np.array(Image.open("chelsea.png").convert("L"))
print("흑백으로 바꾸면:", gray.shape)  # 채널 차원이 사라진다
y, x = 115, 150
print("홍채 픽셀 RGB:", a[y, x], "→ 흑백:", gray[y, x],
      " (직접 계산:", round(a[y, x, 0]*0.299 + a[y, x, 1]*0.587 + a[y, x, 2]*0.114, 1), ")")
