import numpy as np
from PIL import Image

img = Image.open("chelsea.png").convert("RGB")
x = np.array(img.resize((224, 224)), dtype=np.float32)  # (224, 224, 3), 0~255
x = x / 255.0                                               # 0~1
mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std  = np.array([0.229, 0.224, 0.225], dtype=np.float32)
x = (x - mean) / std                                        # 채널마다 평균 0, 표준편차 1 근처로
x = x.transpose(2, 0, 1)                                    # (3, 224, 224)  채널을 맨 앞으로
batch = x[np.newaxis]                                       # (1, 3, 224, 224) 사진 한 장짜리 묶음

print("최종 모양:", batch.shape)
print("숫자 개수:", batch.size)
print("값의 범위:", batch.min().round(2), "~", batch.max().round(2))
print("홍채 근처 픽셀 3채널:", batch[0, :, 86, 74].round(3))
