"""역전파를 제대로 짰는지 확인합니다.
필터 숫자를 아주 조금(0.0000001) 바꿨을 때 손실이 실제로 변한 정도와, 역전파가 계산한 기울기를 비교합니다."""
import numpy as np

from nn import cnn

rng = np.random.default_rng(0)
net = cnn(rng)
for l in net.layers:                       # 비교할 때만 더 정밀한 숫자(float64)를 씁니다
    if hasattr(l, "W"):
        l.W, l.b = l.W.astype(np.float64), l.b.astype(np.float64)
x, y = rng.random((4, 1, 28, 28)), np.array([0, 3, 5, 9])
net.grad(x, y)
conv1, _, _, conv2, _, _, _, dense = net.layers
eps = 1e-7
for name, l in (("첫 번째 합성곱", conv1), ("두 번째 합성곱", conv2), ("마지막 판단 층", dense)):
    grad, worst = l.dW.copy(), 0
    picks = [tuple(rng.integers(0, s) for s in l.W.shape) for _ in range(50)]
    for i, p in enumerate(picks):
        keep = l.W[p]
        l.W[p] = keep + eps; up = net.grad(x, y)
        l.W[p] = keep - eps; down = net.grad(x, y)
        l.W[p] = keep
        real = (up - down) / (2 * eps)
        worst = max(worst, abs(real - grad[p]))
        if i == 0:
            print(f"{name}: 직접 바꿔 본 값 {real:+.8f} / 역전파 {grad[p]:+.8f}")
    print(f"  50개를 비교했을 때 가장 큰 차이 {worst:.1e}")
