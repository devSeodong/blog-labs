"""실험 3. 셰익스피어 희곡으로 배우는 작은 언어모델

글자 하나를 보고 다음 글자를 맞힙니다. 같은 구조에서 바퀴 수만 바꿔 손실, 파일 크기, 계산 시간을 잽니다.

실행: python 3_shakespeare.py [이름] [시드]     이름: two, looped, gated, stacked
"""
import io
import json
import pathlib
import sys
import time
import urllib.request

import torch
from torch import nn
from torch.nn import functional as F

from model import Core, count

URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
SHAPES = {"two": (2, 1), "looped": (2, 3), "gated": (2, 3), "stacked": (6, 1)}
STEPS, BATCH, LENGTH, DIM = 4000, 32, 128, 128


def load():
    path = pathlib.Path("shakespeare.txt")
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(URL).read())
    text = path.read_text()
    chars = sorted(set(text))
    ids = torch.tensor([chars.index(c) for c in text])
    cut = int(len(ids) * 0.9)
    return ids[:cut], ids[cut:], len(chars)


class Writer(nn.Module):
    def __init__(self, vocab, layers, loops, gated=False):
        super().__init__()
        self.char, self.pos = nn.Embedding(vocab, DIM), nn.Embedding(LENGTH, DIM)
        self.core, self.head = Core(DIM, 4, layers, loops, causal=True, gated=gated), nn.Linear(DIM, vocab)

    def forward(self, x, loops=None):
        return self.head(self.core(self.char(x) + self.pos.weight[: x.shape[1]], loops))


@torch.no_grad()
def score(model, data, loops=None):
    """겹치지 않는 조각 400개의 평균 손실"""
    n = (len(data) - 1) // LENGTH
    pick = torch.linspace(0, n - 1, min(n, 400)).long() * LENGTH
    x = torch.stack([data[i : i + LENGTH] for i in pick])
    y = torch.stack([data[i + 1 : i + 1 + LENGTH] for i in pick])
    return F.cross_entropy(model(x, loops).flatten(0, 1), y.flatten()).item()


def run(name, seed):
    torch.manual_seed(seed)
    train, test, vocab = load()
    model = Writer(vocab, *SHAPES[name], gated=name == "gated")
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, STEPS, pct_start=0.05)
    for step in range(1, STEPS + 1):
        i = torch.randint(len(train) - LENGTH - 1, (BATCH,))
        x = torch.stack([train[k : k + LENGTH] for k in i])
        y = torch.stack([train[k + 1 : k + 1 + LENGTH] for k in i])
        loss = F.cross_entropy(model(x).flatten(0, 1), y.flatten())
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        plan.step()
        if step % 500 == 0:
            print(name, seed, step, f"{loss.item():.3f}", flush=True)
    model.eval()
    file = io.BytesIO()
    torch.save(model.state_dict(), file)
    tries = range(1, 9) if name in ("looped", "gated") else [1]
    return {"name": name, "seed": seed, "params": count(model), "core": count(model.core.layers), "file_kb": len(file.getvalue()) / 1024,
            "train": score(model, train), "test": score(model, test), "by_loops": {t: score(model, test, t) for t in tries}}


def speed():
    """학습이 모두 끝난 뒤 따로 잽니다. 128글자를 한 번 계산하는 시간의 중앙값(ms)"""
    x, out = torch.randint(65, (1, LENGTH)), {}
    for name, shape in SHAPES.items():
        model, times = Writer(65, *shape, gated=name == "gated").eval(), []
        with torch.no_grad():
            for _ in range(300):
                t = time.perf_counter()
                model(x)
                times.append((time.perf_counter() - t) * 1000)
        out[name] = sorted(times)[150]
    return out


if __name__ == "__main__":
    torch.set_num_threads(1)
    if sys.argv[1] == "speed":
        r = speed()
        json.dump(r, open("out/shakespeare-speed.json", "w"))
    else:
        r = run(sys.argv[1], int(sys.argv[2]))
        json.dump(r, open(f"out/shakespeare-{r['name']}-{r['seed']}.json", "w"))
    print(r, flush=True)
