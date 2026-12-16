"""ViT-B/16 (Google vit_jax 공개 가중치, ImageNet-21k 사전학습 + ImageNet-1k 미세조정)를 NumPy로 직접 돌리는 최소 구현."""
import json, os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
# 가중치와 클래스 이름은 download_weights.py로 먼저 내려받습니다.
W = np.load(os.environ.get("VIT_NPZ", os.path.join(HERE, "ViT-B_16-224.npz")))
LAB = [v[1] for k, v in sorted(json.load(open(os.path.join(HERE, "imagenet_class_index.json"))).items(), key=lambda t: int(t[0]))]
def gelu(x):
    from scipy.special import erf as E
    return 0.5 * x * (1 + E(x / np.sqrt(2)))
def ln(x, p):
    m = x.mean(-1, keepdims=True); v = x.var(-1, keepdims=True)
    return (x - m) / np.sqrt(v + 1e-6) * W[p + "/scale"] + W[p + "/bias"]
def load(a):
    """uint8 (H,W,3) → 224×224, -1~1"""
    x = np.asarray(Image.fromarray(a).resize((224, 224), Image.BILINEAR), dtype=np.float32)
    return x / 127.5 - 1
def patches(x):
    """(224,224,3) → (196, 768): 16×16 조각을 한 줄로 편 것"""
    return x.reshape(14, 16, 14, 16, 3).transpose(0, 2, 1, 3, 4).reshape(196, 768)
def embed(x, pos=True, perm=None):
    k = W["embedding/kernel"].reshape(768, 768)          # (16*16*3, 768)
    t = patches(x) @ k + W["embedding/bias"]             # 조각 196개 → 토큰 196개
    if perm is not None: t = t[perm]
    t = np.concatenate([W["cls"][0], t], 0)              # 맨 앞에 [CLS] 토큰
    if pos: t = t + W["Transformer/posembed_input/pos_embedding"][0]
    return t
def block(t, i, keep):
    p = f"Transformer/encoderblock_{i}/"; a = p + "MultiHeadDotProductAttention_1/"
    h = ln(t, p + "LayerNorm_0")
    q = np.einsum("nd,dhk->hnk", h, W[a + "query/kernel"]) + W[a + "query/bias"][:, None]
    k = np.einsum("nd,dhk->hnk", h, W[a + "key/kernel"]) + W[a + "key/bias"][:, None]
    v = np.einsum("nd,dhk->hnk", h, W[a + "value/kernel"]) + W[a + "value/bias"][:, None]
    s = q @ k.transpose(0, 2, 1) / 8.0                   # √64
    s = np.exp(s - s.max(-1, keepdims=True)); att = s / s.sum(-1, keepdims=True)   # (12, 197, 197)
    o = np.einsum("hnk,hkd->nd", att @ v, W[a + "out/kernel"]) + W[a + "out/bias"]
    t = t + o
    h = ln(t, p + "LayerNorm_2")
    m = p + "MlpBlock_3/"
    h = gelu(h @ W[m + "Dense_0/kernel"] + W[m + "Dense_0/bias"]) @ W[m + "Dense_1/kernel"] + W[m + "Dense_1/bias"]
    if keep is not None: keep.append(att)
    return t + h
def forward(x, pos=True, perm=None, atts=None, toks=None):
    t = embed(x, pos, perm).astype(np.float64)
    for i in range(12):
        t = block(t, i, atts)
        if toks is not None: toks.append(t)
    c = ln(t, "Transformer/encoder_norm")[0]
    z = c @ W["head/kernel"] + W["head/bias"]
    p = np.exp(z - z.max()); p /= p.sum()
    return p, c
def top(p, n=3): return [(LAB[i], round(float(p[i]) * 100, 1)) for i in np.argsort(-p)[:n]]
CAT = [281, 282, 283, 284, 285]
