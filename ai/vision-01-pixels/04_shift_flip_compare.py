import numpy as np
from PIL import Image

a = np.array(Image.open("chelsea.png").convert("RGB")).astype(np.int16)

def compare(name, x, y):
    diff = np.abs(x - y)
    print(f"{name}: 평균 차이 {diff.mean():.1f}, 바뀐 숫자 {(diff > 0).mean():.1%}")

for k in (1, 10):                                   # 오른쪽으로 k픽셀 이동
    compare(f"{k}픽셀 이동", a[:, k:], a[:, :-k])     # 겹치는 부분끼리 비교
compare("좌우 뒤집기", a, a[:, ::-1])
compare("밝기 +40", a, np.clip(a + 40, 0, 255))

coffee = Image.open("coffee.png").convert("RGB").resize((451, 300))
compare("커피 사진", a, np.array(coffee).astype(np.int16))
