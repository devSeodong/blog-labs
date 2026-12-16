import numpy as np
from PIL import Image
from tensorflow import keras

model = keras.applications.VGG16(weights="imagenet")       # 가중치 1억 3,836만 개
prep = keras.applications.vgg16.preprocess_input
decode = keras.applications.vgg16.decode_predictions
fc2 = keras.Model(model.input, model.get_layer("fc2").output)   # 판단 직전 4,096개

def load(a):
    x = np.array(Image.fromarray(a).resize((224, 224)), dtype=np.float32)
    return prep(x[np.newaxis])

cat = np.array(Image.open("chelsea.png").convert("RGB"))
moved = np.roll(cat, 10, axis=1); moved[:, :10] = cat[:, :1]    # 오른쪽으로 10픽셀
flipped = cat[:, ::-1].copy()                                   # 좌우 뒤집기

base = fc2.predict(load(cat), verbose=0)[0]
for name, a in [("원본", cat), ("10픽셀 이동", moved), ("좌우 뒤집기", flipped)]:
    x = load(a)
    _, label, p = decode(model.predict(x, verbose=0), top=1)[0][0]
    f = fc2.predict(x, verbose=0)[0]
    cos = f @ base / np.linalg.norm(f) / np.linalg.norm(base)
    print(f"{name}: {label} {p:.1%}, 원본과 유사도 {cos:.3f}")
