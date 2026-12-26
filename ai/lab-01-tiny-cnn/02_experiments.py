"""조건을 바꿔 가며 학습하고 results/<이름>-<시드>.json에 정답률을 저장합니다.
python 02_experiments.py <조건> <시드>   (조건을 생략하면 전부 차례로 실행합니다)"""
import json
import pathlib
import sys

import numpy as np

from common import CLASSES, accuracy, fit, load, shift
from nn import cnn, linear, mlp

OUT = pathlib.Path("results")
SEEDS = 3


def shuffled(*sets):
    """모든 그림의 픽셀 자리를 똑같은 규칙으로 뒤섞습니다. 숫자는 그대로이고 이웃 관계만 사라집니다."""
    order = np.random.default_rng(777).permutation(784)
    return [s.reshape(len(s), -1)[:, order].reshape(s.shape) for s in sets]


def run(cond, seed):
    rng = np.random.default_rng(seed)
    size = int(cond.split("_")[1]) if cond.startswith(("cnnN", "mlpN")) else 3000
    x, y, xt, yt = load(size)
    if cond.endswith("shuffle"):
        x, xt = shuffled(x, xt)
    net = {"linear": lambda: linear(rng), "mlpbig": lambda: mlp(rng, 64), "freeze1": lambda: cnn(rng, 1), "freeze2": lambda: cnn(rng, 2)}.get(
        cond, lambda: (cnn if cond.startswith("cnn") else mlp)(rng))()
    curve = [(0, accuracy(net, xt, yt))]
    keep = {}

    def watch(s, loss):
        if cond == "cnn" and seed == 0 and s in (1, 3, 10, 30, 100, 300, 600, 1200, 2400):
            curve.append((s, accuracy(net, xt, yt)))
            keep[f"w{s}"] = net.layers[0].W.copy()

    if cond == "cnn" and seed == 0:
        keep["w0"] = net.layers[0].W.copy()
    fit(net, x, y, rng, on_step=watch)
    z = net.predict(xt)
    res = {"cond": cond, "seed": seed, "size": net.size(), "acc": float((z.argmax(1) == yt).mean()),
           "train_acc": accuracy(net, x, y), "curve": curve}
    if cond in ("cnn", "mlp", "mlpbig"):
        res["shift"] = {d: float(np.mean([accuracy(net, shift(xt, *v), yt) for v in ((d, 0), (-d, 0), (0, d), (0, -d))]))
                        for d in (1, 2, 3, 4)}
        cm = np.zeros((10, 10), int)
        np.add.at(cm, (yt, z.argmax(1)), 1)
        res["confusion"] = cm.tolist()
    if cond == "cnn":
        # 첫 번째 층 필터를 하나씩 끄면(출력을 0으로) 어떤 낙서를 못 알아보게 되는지
        relu, off = net.layers[1], []
        orig = relu.forward
        for f in range(8):
            def cut(a, f=f):
                a = orig(a).copy()
                a[:, f] = 0
                return a
            relu.forward = cut
            p = net.predict(xt).argmax(1)
            off.append([float((p[yt == c] == c).mean()) for c in range(10)])
        relu.forward = orig
        res["filter_off"] = off
    if seed == 0 and cond in ("cnn", "mlp"):
        for i, l in enumerate([l for l in net.layers if hasattr(l, "W")]):
            keep[f"L{i}W"], keep[f"L{i}b"] = l.W, l.b
        np.savez(OUT / f"{cond}.npz", **keep)
    (OUT / f"{cond}-{seed}.json").write_text(json.dumps(res, ensure_ascii=False))
    print(f"{cond:14s} 시드 {seed}  숫자 {res['size']:6,}개  학습 {res['train_acc']:.1%}  시험 {res['acc']:.1%}", flush=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    conds = ["cnn", "linear", "mlp", "mlpbig", "cnn_shuffle", "mlp_shuffle", "freeze1", "freeze2"] + \
            [f"{m}N_{n}" for m in ("cnn", "mlp") for n in (10, 30, 100, 300, 1000)]
    if len(sys.argv) == 3:
        run(sys.argv[1], int(sys.argv[2]))
    else:
        for c in conds:
            for s in range(SEEDS):
                run(c, s)
