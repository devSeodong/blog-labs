"""NumPy만으로 만든 신경망 부품. 부품마다 forward(앞으로 계산)와 backward(기울기 계산)가 있습니다."""
import numpy as np


class Conv:
    """3×3 필터 여러 장을 그림 위에서 한 칸씩 옮기며 곱하고 더합니다."""

    def __init__(self, c_in, c_out, rng, k=3):
        self.k = k
        self.W = (rng.standard_normal((c_in * k * k, c_out)) * np.sqrt(2 / (c_in * k * k))).astype(np.float32)
        self.b = np.zeros(c_out, np.float32)

    def forward(self, x):                                   # x: (장수, 채널, 세로, 가로)
        n, c, h, w = x.shape
        k, oh, ow = self.k, h - self.k + 1, w - self.k + 1
        self.shape = x.shape
        # 필터가 놓일 자리마다 그 아래 숫자를 한 줄로 펴서 모읍니다
        col = np.empty((n, c, k, k, oh, ow), x.dtype)
        for i in range(k):
            for j in range(k):
                col[:, :, i, j] = x[:, :, i:i + oh, j:j + ow]
        self.col = col.transpose(0, 4, 5, 1, 2, 3).reshape(-1, c * k * k)
        out = self.col @ self.W + self.b                    # 곱하고 더하기
        return out.reshape(n, oh, ow, -1).transpose(0, 3, 1, 2)

    def backward(self, g):                                  # g: 출력이 바뀔 때 손실이 바뀌는 정도
        n, c, h, w = self.shape
        k, oh, ow = self.k, h - self.k + 1, w - self.k + 1
        g = g.transpose(0, 2, 3, 1).reshape(-1, g.shape[1])
        self.dW, self.db = self.col.T @ g, g.sum(0)         # 필터 숫자 하나하나의 책임
        back = (g @ self.W.T).reshape(n, oh, ow, c, k, k).transpose(0, 3, 4, 5, 1, 2)
        dx = np.zeros(self.shape, g.dtype)
        for i in range(k):
            for j in range(k):
                dx[:, :, i:i + oh, j:j + ow] += back[:, :, i, j]
        return dx


class ReLU:
    """음수를 0으로 만듭니다."""

    def forward(self, x):
        self.on = x > 0
        return x * self.on

    def backward(self, g):
        return g * self.on


class Pool:
    """2×2 칸에서 가장 큰 값만 남깁니다."""

    def forward(self, x):
        n, c, h, w = x.shape
        self.shape, h, w = x.shape, h // 2, w // 2
        t = x[:, :, :h * 2, :w * 2].reshape(n, c, h, 2, w, 2).transpose(0, 1, 2, 4, 3, 5).reshape(n, c, h, w, 4)
        self.idx = t.argmax(-1)[..., None]
        return np.take_along_axis(t, self.idx, -1)[..., 0]

    def backward(self, g):
        n, c, h, w = g.shape
        t = np.zeros((n, c, h, w, 4), g.dtype)
        np.put_along_axis(t, self.idx, g[..., None], -1)    # 뽑힌 칸에만 책임을 돌려줍니다
        dx = np.zeros(self.shape, g.dtype)
        dx[:, :, :h * 2, :w * 2] = t.reshape(n, c, h, w, 2, 2).transpose(0, 1, 2, 4, 3, 5).reshape(n, c, h * 2, w * 2)
        return dx


class Flatten:
    def forward(self, x):
        self.shape = x.shape
        return x.reshape(len(x), -1)

    def backward(self, g):
        return g.reshape(self.shape)


class Dense:
    """모든 입력을 모든 출력에 연결합니다."""

    def __init__(self, n_in, n_out, rng):
        self.W = (rng.standard_normal((n_in, n_out)) * np.sqrt(2 / n_in)).astype(np.float32)
        self.b = np.zeros(n_out, np.float32)

    def forward(self, x):
        self.x = x
        return x @ self.W + self.b

    def backward(self, g):
        self.dW, self.db = self.x.T @ g, g.sum(0)
        return g @ self.W.T


def softmax(z):
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


class Net:
    def __init__(self, layers, frozen=()):
        self.layers = layers
        self.trained = [l for l in layers if hasattr(l, "W") and l not in frozen]
        self.m = [[np.zeros_like(l.W), np.zeros_like(l.b)] for l in self.trained]
        self.v = [[np.zeros_like(l.W), np.zeros_like(l.b)] for l in self.trained]
        self.t = 0

    def size(self):
        return sum(l.W.size + l.b.size for l in self.layers if hasattr(l, "W"))

    def forward(self, x):
        for l in self.layers:
            x = l.forward(x)
        return x

    def grad(self, x, y):
        """손실을 구하고, 뒤에서 앞으로 가며 숫자마다의 기울기를 구합니다."""
        p = softmax(self.forward(x))
        loss = -np.log(p[np.arange(len(y)), y] + 1e-9).mean()
        g = p.copy()
        g[np.arange(len(y)), y] -= 1
        g = g / len(y)
        for l in reversed(self.layers):
            g = l.backward(g)
        return float(loss)

    def step(self, x, y, lr=1e-3):
        """기울기의 반대쪽으로 숫자를 조금씩 옮깁니다(Adam)."""
        loss = self.grad(x, y)
        self.t += 1
        for l, m, v in zip(self.trained, self.m, self.v):
            for i, (w, d) in enumerate(((l.W, l.dW), (l.b, l.db))):
                m[i] += 0.1 * (d - m[i])
                v[i] += 0.001 * (d * d - v[i])
                w -= lr * (m[i] / (1 - 0.9 ** self.t)) / (np.sqrt(v[i] / (1 - 0.999 ** self.t)) + 1e-8)
        return loss

    def predict(self, x):
        return np.concatenate([self.forward(x[i:i + 500]) for i in range(0, len(x), 500)])


def cnn(rng, freeze=0, classes=10):
    """합성곱 8장 → 풀링 → 합성곱 16장 → 풀링 → 판단. freeze는 학습시키지 않을 합성곱 층의 수입니다."""
    c1, c2 = Conv(1, 8, rng), Conv(8, 16, rng)
    return Net([c1, ReLU(), Pool(), c2, ReLU(), Pool(), Flatten(), Dense(16 * 5 * 5, classes, rng)], [c1, c2][:freeze])


def mlp(rng, hidden=7, classes=10):
    """합성곱 없이 모든 픽셀을 바로 연결한 비교용 신경망입니다."""
    return Net([Flatten(), Dense(784, hidden, rng), ReLU(), Dense(hidden, classes, rng)])


def linear(rng, classes=10):
    """픽셀 784개를 답 10개에 곧바로 연결한, 가장 단순한 비교 대상입니다."""
    return Net([Flatten(), Dense(784, classes, rng)])
