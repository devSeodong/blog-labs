import numpy as np

from get_data import CLASSES  # noqa: F401

PER_CLASS_TEST = 1000


def load(per_class=3000):
    """종류마다 앞의 1,000장은 시험용, 그다음 장들은 학습용입니다. 두 묶음은 겹치지 않습니다."""
    x = np.load("data.npz")["x"].astype(np.float32) / 255
    te, tr = x[:, :PER_CLASS_TEST], x[:, PER_CLASS_TEST:PER_CLASS_TEST + per_class]
    label = lambda a: np.repeat(np.arange(len(a)), a.shape[1])
    flat = lambda a: a.reshape(-1, 1, 28, 28)
    return flat(tr), label(tr), flat(te), label(te)


def fit(net, x, y, rng, steps=2400, batch=100, on_step=None):
    order = np.array([], int)
    for s in range(steps):
        if len(order) < batch:
            order = np.concatenate([order, rng.permutation(len(x))])
        idx, order = order[:batch], order[batch:]
        loss = net.step(x[idx], y[idx], lr=2e-3 if s < steps * 2 // 3 else 5e-4)
        if on_step:
            on_step(s + 1, loss)
    return net


def accuracy(net, x, y):
    return float((net.predict(x).argmax(1) == y).mean())


def shift(x, dx, dy=0):
    """그림을 옆(dx)이나 아래(dy)로 옮기고 빈자리는 0으로 채웁니다."""
    out = np.zeros_like(x)
    h, w = x.shape[-2:]
    out[..., max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = \
        x[..., max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out
