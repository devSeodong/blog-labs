import numpy as np
from PIL import Image
import vit            # 구글이 공개한 ViT-B/16 가중치를 NumPy로 직접 계산하는 파일

cat = np.array(Image.open("chelsea.png").convert("RGB"))
x = vit.load(cat)                                   # 224x224로 줄이고 -1~1로
print("사진:", x.shape, "=", x.size, "개 숫자")

# 1) 16x16 조각으로 자르고, 조각 하나를 숫자 한 줄로 펴기
patches = x.reshape(14, 16, 14, 16, 3).transpose(0, 2, 1, 3, 4).reshape(196, 768)
print("조각:", patches.shape, "← 조각 196개, 조각마다 16x16x3 = 768개 숫자")

# 2) 조각마다 같은 표(768x768)를 곱해 '토큰'으로 바꾸기
W = vit.W["embedding/kernel"].reshape(768, 768)
tokens = patches @ W + vit.W["embedding/bias"]
print("토큰:", tokens.shape)

# 3) 맨 앞에 [CLS] 토큰을 붙이고, 자리마다 위치 임베딩을 더하기
tokens = np.concatenate([vit.W["cls"][0], tokens])
tokens = tokens + vit.W["Transformer/posembed_input/pos_embedding"][0]
print("트랜스포머 입력:", tokens.shape)

p, _ = vit.forward(x)
print("판단:", vit.top(p, 3))
