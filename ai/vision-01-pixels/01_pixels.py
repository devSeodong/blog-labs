from PIL import Image
import numpy as np

img = Image.open("chelsea.png").convert("RGB")
a = np.array(img)

print("모양(shape):", a.shape)          # (세로, 가로, 채널)
print("자료형:", a.dtype)
print("숫자 개수:", a.size)
print("눈동자 픽셀 (y=112, x=172):", a[112, 172])
print("홍채 픽셀 (y=115, x=150):", a[115, 150])
print("코 픽셀 (y=240, x=265):", a[240, 265])
print("홍채 근처 4x4 조각의 빨강(R) 값:")
print(a[108:112, 150:154, 0])
