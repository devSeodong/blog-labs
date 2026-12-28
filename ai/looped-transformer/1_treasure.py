"""실험 1. 보물찾기 쪽지 따라가기

장소가 24곳 있고, 장소마다 다음에 갈 곳을 적은 쪽지가 있습니다. 출발점에서 쪽지를 끝까지 따라가면 어디에 도착할까요?
학습할 때는 1~6번 옮겨 가면 끝나는 문제만 보여 주고, 시험에는 12번까지 옮겨 가는 문제를 냅니다.

실행: python 1_treasure.py [이름] [시드]     이름: one, looped, stacked
"""
import json
import sys
import time

import torch
from torch import nn
from torch.nn import functional as F

from model import Core, count

PLACES, ENDS, TRAIN_MAX, TEST_MAX = 24, 4, 6, 12
TURNS_MAX = 8  # 반복 모델은 1~8바퀴를 섞어 배웁니다. 바퀴 수는 늘 옮겨 가는 횟수 이상입니다
SHAPES = {"one": (1, 1), "looped": (1, 6), "stacked": (6, 1)}  # (층 수, 바퀴 수)
STEPS, BATCH, DIM = 4000, 128, 64


def make(n, low, high, gen):
    """쪽지 묶음 n개. 길이 네 갈래로 나뉘고 끝도 네 곳이라, 끝 중에서 찍으면 25%입니다."""
    order = torch.rand(n, PLACES, generator=gen).argsort(1)
    hops = torch.randint(low, high + 1, (n,), generator=gen)
    # 앞의 hops+1곳이 정답 길, 나머지는 가짜 길 3개로 나눕니다
    cut = torch.rand(n, PLACES, generator=gen)
    pos = torch.arange(PLACES).expand(n, -1)
    cut[pos <= hops[:, None]] = -1
    cut[:, -1] = -1
    is_end = torch.zeros(n, PLACES, dtype=torch.bool)
    is_end.scatter_(1, cut.topk(ENDS - 2, 1).indices, True)
    is_end.scatter_(1, hops[:, None], True)
    is_end[:, -1] = True
    nxt = torch.where(is_end, order, order.roll(-1, 1))  # 끝에는 자기 자신이 적혀 있습니다
    notes = torch.empty_like(order).scatter_(1, order, nxt)
    return notes, order[:, 0], order.gather(1, hops[:, None])[:, 0], hops


class Hunter(nn.Module):
    def __init__(self, layers, loops):
        super().__init__()
        self.place, self.note = nn.Embedding(PLACES, DIM), nn.Embedding(PLACES, DIM)
        self.start = nn.Embedding(PLACES, DIM)
        self.core, self.head = Core(DIM, 4, layers, loops), nn.Linear(DIM, PLACES)

    def forward(self, notes, start, loops=None, every=False):
        x = torch.cat([self.place.weight + self.note(notes), self.start(start)[:, None]], 1)
        h = self.core(x, loops, every)
        return [self.head(s[:, -1]) for s in h] if every else self.head(h[:, -1])


@torch.no_grad()
def exam(model, loops, n=2000):
    gen, out = torch.Generator().manual_seed(999), {}
    for hop in range(1, TEST_MAX + 1):
        notes, start, goal, _ = make(n, hop, hop, gen)
        out[hop] = (model(notes, start, loops).argmax(1) == goal).float().mean().item()
    return out


def train(name, seed, log=True):
    torch.manual_seed(seed)
    gen, model = torch.Generator().manual_seed(seed), Hunter(*SHAPES[name])
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=0.01)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, STEPS, pct_start=0.05)
    t0 = time.time()
    for step in range(1, STEPS + 1):
        turns = int(torch.randint(1, TURNS_MAX + 1, (1,), generator=gen))
        notes, start, goal, _ = make(BATCH, 1, min(turns, TRAIN_MAX), gen)  # 세 모델이 같은 문제를 봅니다
        loss = F.cross_entropy(model(notes, start, turns if name == "looped" else None), goal)
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        plan.step()
        if log and step % 500 == 0:
            print(name, seed, step, f"{loss.item():.3f}", f"{time.time() - t0:.0f}s", flush=True)
    return model


if __name__ == "__main__":
    torch.set_num_threads(1)
    names = [sys.argv[1]] if len(sys.argv) > 1 else list(SHAPES)
    seeds = [int(sys.argv[2])] if len(sys.argv) > 2 else [0, 1, 2]
    for name in names:
        for seed in seeds:
            model = train(name, seed)
            tries = [1, 2, 3, 4, 6, 8, 10, 12, 16, 24] if name == "looped" else [1]
            result = {"params": count(model), "core": count(model.core.layers), "acc": {t: exam(model, t) for t in tries}}
            json.dump(result, open(f"out/treasure-{name}-{seed}.json", "w"))
            torch.save(model.state_dict(), f"out/treasure-{name}-{seed}.pt")
            print(name, seed, {t: [round(v, 2) for v in a.values()] for t, a in result["acc"].items()}, flush=True)
