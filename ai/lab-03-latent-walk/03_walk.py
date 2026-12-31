"""잠재공간을 걸어 보는 실험들입니다. 실행: python 03_walk.py <생성 모델 h5> <facenet 가중치> [실험 이름...]
push      얼굴 40장을 미소·나이·안경 방향으로 1~6걸음 (z와 w)
layers    18개 층 가운데 일부에만 방향을 더하기
fix       나이와 미소에 딸려 오는 안경 떼기
samples   방향을 찾는 데 쓴 얼굴 수를 줄이기
between   안경 없는 얼굴에서 안경 쓴 얼굴까지 17칸으로 나눠 걷기"""
import json
import os
import sys

import numpy as np
import torch

import importlib
from face_model import Face
from judges import Judges

small, PSI = (lambda m: (m.small, m.PSI))(importlib.import_module("01_faces"))
dirs = importlib.import_module("02_directions")
NAMES, TRAIN = dirs.NAMES, dirs.TRAIN


class Lab:
    def __init__(self, model, facenet):
        self.g, self.j = Face(model), Judges(facenet)
        self.d, self.s, self.v = np.load("faces.npz"), dict(np.load("scores.npz")), np.load("directions.npz")
        self.z, self.w, self.img = self.d["z"], self.d["w"], self.d["img"]
        s = self.s                                                # 시험용: 방향을 찾을 때 쓰지 않은, 웃지 않고 안경이 없는 20~40세 얼굴 40장
        ok = (s["smile"] < 0.2) & (s["glasses"] < 0.1) & (s["age"] > 20) & (s["age"] < 40)
        self.test = [i for i in range(TRAIN, len(ok)) if ok[i]][:40]

    def z2w(self, z):
        return self.g.mean + PSI * (self.g.to_w(torch.tensor(z, dtype=torch.float32)) - self.g.mean)

    def draw(self, w):
        w = torch.as_tensor(w, dtype=torch.float32)
        return np.concatenate([small(self.g.draw(w[i:i + 8])) for i in range(0, len(w), 8)])

    def change(self, w, ids):
        """그린 얼굴을 채점해 원래 얼굴과의 차이를 돌려줍니다."""
        img = self.draw(w)
        n = self.j(img)
        r = {k: (n[k] - self.s[k][ids]) for k in NAMES}
        r["same"] = (n["id"] * self.s["id"][ids]).sum(1)
        return {k: [round(float(x), 4) for x in v] for k, v in r.items()}, img


def push(L, res):
    for space in "wz":
        for n in NAMES:
            for k in (1, 2, 3, 4, 6):
                x = (L.w if space == "w" else L.z)[L.test] + k * L.v[f"{space}_{n}_step"] * L.v[f"{space}_{n}"]
                res[f"{space}_{n}_{k}"], img = L.change(x if space == "w" else L.z2w(x), L.test)
                np.save(f"img/push_{space}_{n}_{k}.npy", img)


def layers(L, res):
    for n in NAMES:
        for part, (a, b) in {"0-3": (0, 4), "4-7": (4, 8), "8-17": (8, 18)}.items():
            x = np.repeat(L.w[L.test][:, None], 18, 1)
            x[:, a:b] += 3 * L.v[f"w_{n}_step"] * L.v[f"w_{n}"]
            res[f"{n}_{part}"], img = L.change(x, L.test)
            np.save(f"img/layers_{n}_{part}.npy", img)


def fix(L, res):
    """나이와 미소 방향으로 걸을 때 딸려 오는 안경을 떼는 세 가지 방법"""
    g, gs = L.v["w_glasses"], L.v["w_glasses_step"]
    bare = L.s["glasses"][:TRAIN] < 0.1
    for n, k in (("age", 2), ("smile", 3)):
        v, step, x0 = L.v[f"w_{n}"], L.v[f"w_{n}_step"], L.w[L.test]
        p = v - (v @ g) * g                                       # 1. 안경 방향과 겹치는 성분 빼기
        y = dirs.labels(L.s, n)[:TRAIN]
        q, _, _ = dirs.direction(L.w[:TRAIN][bare], y[bare])      # 2. 안경 쓴 얼굴을 빼고 방향을 다시 찾기
        ways = {"그대로": k * step * v, "성분 빼기": k * step * p / np.linalg.norm(p), "안경 없는 얼굴로": k * step * q}
        for c in (0.5, 1, 1.5):
            ways[f"안경 반대로 {c}"] = k * step * v - c * gs * g    # 3. 안경 방향으로 거꾸로 걷기
        for name, m in ways.items():
            res[f"{n}_{name}"], img = L.change(x0 + m, L.test)
            np.save(f"img/fix_{n}_{name}.npy", img)


def samples(L, res):
    for n in NAMES:
        y = dirs.labels(L.s, n)[:TRAIN]
        for size in (10, 40, 160):                                # '그렇다'와 '아니다'를 절반씩
            r = np.random.default_rng(size)
            for t in range(2):
                pick = np.concatenate([r.choice(np.flatnonzero(y == c), size // 2, replace=False) for c in (0, 1)])
                v, _, _ = dirs.direction(L.w[:TRAIN][pick], y[pick])
                res[f"{n}_{size}_{t}"], img = L.change(L.w[L.test[:20]] + 3 * L.v[f"w_{n}_step"] * v, L.test[:20])
                res[f"{n}_{size}_{t}"]["cos"] = round(float(v @ L.v[f"w_{n}"]), 3)
                np.save(f"img/samples_{n}_{size}_{t}.npy", img)


def between(L, res):
    s = L.s
    b = [i for i in range(TRAIN, len(s["age"])) if s["glasses"][i] > 0.8 and s["age"][i] > 20][:16]
    a = L.test[:len(b)]
    for space in "wz":
        im, sc = [], []
        for t in np.linspace(0, 1, 17):
            if space == "w":
                x = (1 - t) * L.w[a] + t * L.w[b]
            else:
                x = L.z2w((1 - t) * L.z[a] + t * L.z[b])
            im.append(L.draw(x)); sc.append(L.j(im[-1]))
        e = np.stack([q["id"] for q in sc])
        res[space] = {"a": a, "b": b, "glasses": np.stack([q["glasses"] for q in sc]).round(4).tolist(), "age": np.stack([q["age"] for q in sc]).round(2).tolist(),
                      "smile": np.stack([q["smile"] for q in sc]).round(4).tolist(), "like_a": (e * e[0]).sum(2).round(4).tolist(), "like_b": (e * e[-1]).sum(2).round(4).tolist(),
                      "move": (1 - (e[1:] * e[:-1]).sum(2)).round(4).tolist()}
        np.save(f"img/between_{space}.npy", np.stack(im))


if __name__ == "__main__":
    os.makedirs("img", exist_ok=True)
    L = Lab(*sys.argv[1:3])
    print("시험 얼굴", len(L.test), flush=True)
    for f in [f for f in (push, layers, fix, samples, between) if len(sys.argv) < 4 or f.__name__ in sys.argv[3:]]:
        res = {"test": L.test, "before": {k: [round(float(x), 4) for x in L.s[k][L.test]] for k in NAMES}}
        f(L, res)
        json.dump(res, open(f"results_{f.__name__}.json", "w"))
        print(f.__name__, "끝", flush=True)
