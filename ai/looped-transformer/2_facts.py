"""실험 2. 규칙이 없는 사실 외우기

"17번 사람의 42번 정보는 5" 같은 무작위 사실을 외우게 합니다. 규칙이 없어서 계산으로는 알아낼 수 없고, 가중치에 저장해야만 맞힐 수 있습니다.

실행: python 2_facts.py [이름] [사실 개수] [시드]
"""
import json
import math
import sys

import torch
from torch import nn
from torch.nn import functional as F

from model import Core, count

PEOPLE, KINDS, VALUES, DIM = 256, 128, 32, 32
SHAPES = {"one": (1, 1), "looped": (1, 6), "stacked": (6, 1)}
STEPS, BATCH = 15000, 1024


class Memory(nn.Module):
    def __init__(self, layers, loops):
        super().__init__()
        self.person, self.kind = nn.Embedding(PEOPLE, DIM), nn.Embedding(KINDS, DIM)
        self.core, self.head = Core(DIM, 4, layers, loops), nn.Linear(DIM, VALUES)

    def forward(self, person, kind):
        return self.head(self.core(torch.stack([self.person(person), self.kind(kind)], 1))[:, -1])


def run(name, facts, seed):
    torch.manual_seed(seed)
    where = torch.randperm(PEOPLE * KINDS)[:facts]
    person, kind, value = where // KINDS, where % KINDS, torch.randint(VALUES, (facts,))
    model = Memory(*SHAPES[name])
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=0)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, STEPS, pct_start=0.05)
    for _ in range(STEPS):
        i = torch.randint(facts, (BATCH,))
        loss = F.cross_entropy(model(person[i], kind[i]), value[i])
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        plan.step()
    with torch.no_grad():
        out = model(person, kind)
        # 아무것도 못 외우면 사실 하나에 log2(32)=5비트를 틀립니다. 줄어든 만큼이 외운 양입니다
        bits = facts * (math.log2(VALUES) - F.cross_entropy(out, value).item() / math.log(2))
        return {"name": name, "facts": facts, "seed": seed, "acc": (out.argmax(1) == value).float().mean().item(),
                "bits": bits, "core": count(model.core.layers), "params": count(model)}


if __name__ == "__main__":
    torch.set_num_threads(1)
    r = run(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
    print(r, flush=True)
    json.dump(r, open(f"out/facts-{r['name']}-{r['facts']}-{r['seed']}.json", "w"))
