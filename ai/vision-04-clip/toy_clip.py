"""대조 학습 장난감: 사진 인코더·글 인코더(각각 선형 + 길이 정규화)를 InfoNCE로 함께 학습. 2차원이라 원 위에 그림.
출력 toy.json (프레임별 좌표, 유사도 행렬, 손실)"""
import json, numpy as np
rng = np.random.default_rng(7)
K, DC, DI, DT = 6, 8, 24, 20
C = rng.normal(size=(K, DC))
Mi, Mt = rng.normal(size=(DI, DC)), rng.normal(size=(DT, DC))
X = C @ Mi.T + 0.3 * rng.normal(size=(K, DI))   # 사진 특징 (사진마다 다른 형식)
Y = C @ Mt.T + 0.3 * rng.normal(size=(K, DT))   # 글 특징
Wi, Wt = 0.3 * rng.normal(size=(2, DI)), 0.3 * rng.normal(size=(2, DT))
s, lr = 8.0, 0.08
def fwd(W, A):
    Z = A @ W.T; n = np.linalg.norm(Z, axis=1, keepdims=True); return Z, n, Z / n
def back(W, A, Z, n, U, dU):
    dZ = (dU - (dU * U).sum(1, keepdims=True) * U) / n; return dZ.T @ A
frames = []
for step in range(161):
    Zi, ni, U = fwd(Wi, X); Zt, nt, V = fwd(Wt, Y)
    L = s * U @ V.T
    P = np.exp(L - L.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
    Q = np.exp(L.T - L.T.max(1, keepdims=True)); Q /= Q.sum(1, keepdims=True)
    loss = (-np.log(np.diag(P)).mean() - np.log(np.diag(Q)).mean()) / 2
    if step % 4 == 0:
        frames.append({"step": step, "img": U.round(4).tolist(), "txt": V.round(4).tolist(), "sim": (U @ V.T).round(3).tolist(), "loss": round(float(loss), 4)})
    G = ((P - np.eye(K)) + (Q - np.eye(K)).T) / (2 * K) * s   # dLoss/dLogits
    dU, dV = G @ V, G.T @ U
    Wi -= lr * back(Wi, X, Zi, ni, U, dU) * 10; Wt -= lr * back(Wt, Y, Zt, nt, V, dV) * 10
json.dump(frames, open("toy.json", "w"))
print(frames[0]["loss"], frames[-1]["loss"], np.diag(np.array(frames[-1]["sim"])).round(2), np.array(frames[0]["sim"]).round(2)[0])
