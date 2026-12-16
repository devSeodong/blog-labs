import numpy as np
from PIL import Image
import vit

img = np.array(Image.open("chelsea.png").convert("RGB").resize((224, 224)))
x = img / 127.5 - 1
rng = np.random.default_rng(3)
perm = rng.permutation(196)                    # 조각 196개의 순서를 무작위로 섞기

for name, kw in [("원본", {}),
                 ("조각 순서 섞기", {"perm": perm}),
                 ("위치 임베딩 빼기", {"pos": False}),
                 ("위치 임베딩 빼고 조각 섞기", {"pos": False, "perm": perm})]:
    p, c = vit.forward(x, **kw)
    print(f"{name:<16} 고양이 계열 {p[vit.CAT].sum():6.1%} | 1등 {vit.top(p, 1)[0]}")
