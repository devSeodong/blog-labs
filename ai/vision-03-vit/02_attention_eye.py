import numpy as np
from PIL import Image
import vit

def attention(t, layer):
    """한 층의 셀프 어텐션: 모든 토큰이 모든 토큰을 얼마나 볼지 계산"""
    a = f"Transformer/encoderblock_{layer}/MultiHeadDotProductAttention_1/"
    h = vit.ln(t, f"Transformer/encoderblock_{layer}/LayerNorm_0")
    q = np.einsum("nd,dhk->hnk", h, vit.W[a + "query/kernel"]) + vit.W[a + "query/bias"][:, None]
    k = np.einsum("nd,dhk->hnk", h, vit.W[a + "key/kernel"]) + vit.W[a + "key/bias"][:, None]
    s = q @ k.transpose(0, 2, 1) / np.sqrt(64)          # 질문(Q)·열쇠(K) 내적 → (12머리, 197, 197)
    s = np.exp(s - s.max(-1, keepdims=True))
    return s / s.sum(-1, keepdims=True)                  # 소프트맥스: 한 줄의 합 = 1

img = np.array(Image.open("chelsea.png").convert("RGB").resize((224, 224)))
t = vit.embed(img / 127.5 - 1)
eye = 1 + 5 * 14 + 5                                     # 왼쪽 눈 조각 (5행 5열), 앞의 1은 [CLS]
yx = np.array([(i // 14, i % 14) for i in range(196)])
for layer in range(12):
    att = attention(t, layer)
    if layer in (0, 11):
        w = att[:, eye, 1:].mean(0)                      # 12개 머리 평균, 조각 196개에 대한 비중
        far = np.linalg.norm(yx - (5, 5), axis=1) * 16   # 눈 조각에서 떨어진 거리(픽셀)
        top = np.argsort(-w)[:3]
        print(f"{layer + 1}층: 눈 조각이 가장 많이 보는 조각 {[(int(yx[i][0]), int(yx[i][1])) for i in top]}",
              f"| 평균 거리 {(w * far).sum() / w.sum():.0f}픽셀")
    t = vit.block(t, layer, None)                        # 다음 층으로
