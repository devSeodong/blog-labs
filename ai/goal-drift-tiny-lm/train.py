"""파라미터 60만 개짜리 글자 단위 언어모델을 셰익스피어 희곡으로 학습시키고,
학습 단계마다 무엇을 쓰는지 기록합니다. GPU 없이 CPU에서 돌아갑니다.

    pip install torch
    python train.py            # results.json 생성
"""
import json
import math
import platform
import re
import time
import urllib.request
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
URL = "https://storage.googleapis.com/download.tensorflow.org/data/shakespeare.txt"
BLOCK, DIM, HEADS, LAYERS = 128, 128, 4, 3   # 한 번에 보는 글자 수, 벡터 크기, 헤드, 층
BATCH, STEPS, LR = 32, 3000, 2e-3
SAMPLE_AT = [0, 100, 300, 1000, 3000]
torch.manual_seed(1217)


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.ln1, self.ln2 = nn.LayerNorm(DIM), nn.LayerNorm(DIM)
        self.qkv, self.out = nn.Linear(DIM, 3 * DIM), nn.Linear(DIM, DIM)
        self.mlp = nn.Sequential(nn.Linear(DIM, 4 * DIM), nn.GELU(), nn.Linear(4 * DIM, DIM))

    def forward(self, x):
        b, t, _ = x.shape
        q, k, v = (z.view(b, t, HEADS, -1).transpose(1, 2) for z in self.qkv(self.ln1(x)).chunk(3, -1))
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + self.out(y.transpose(1, 2).reshape(b, t, DIM))
        return x + self.mlp(self.ln2(x))


class TinyLM(nn.Module):
    def __init__(self, vocab):
        super().__init__()
        self.tok, self.pos = nn.Embedding(vocab, DIM), nn.Embedding(BLOCK, DIM)
        self.blocks = nn.Sequential(*[Block() for _ in range(LAYERS)])
        self.ln = nn.LayerNorm(DIM)
        self.head = nn.Linear(DIM, vocab, bias=False)
        self.head.weight = self.tok.weight          # 입력과 출력이 같은 글자표를 씁니다
        nn.init.normal_(self.tok.weight, std=0.02)
        nn.init.normal_(self.pos.weight, std=0.02)

    def forward(self, x):
        h = self.tok(x) + self.pos(torch.arange(x.shape[1]))
        return self.head(self.ln(self.blocks(h)))


def main():
    path = HERE / "shakespeare.txt"
    if not path.exists():
        urllib.request.urlretrieve(URL, path)
    text = path.read_text(encoding="utf-8")
    chars = sorted(set(text))
    stoi = {c: i for i, c in enumerate(chars)}
    data = torch.tensor([stoi[c] for c in text])
    cut = int(len(data) * 0.9)
    train, val = data[:cut], data[cut:]             # 뒤쪽 10%는 학습에 쓰지 않습니다
    words = set(re.findall(r"[a-z']+", text[:cut].lower()))

    def batch(src, n=BATCH):
        i = torch.randint(len(src) - BLOCK - 1, (n,))
        return torch.stack([src[j:j + BLOCK] for j in i]), torch.stack([src[j + 1:j + BLOCK + 1] for j in i])

    model = TinyLM(len(chars))
    params = sum(p.numel() for p in model.parameters())

    def loss_of(x, y):
        return F.cross_entropy(model(x).view(-1, len(chars)), y.reshape(-1))

    @torch.no_grad()
    def sample(n, many=1):
        x = torch.full((many, 1), stoi["\n"])
        for _ in range(n):
            p = F.softmax(model(x[:, -BLOCK:])[:, -1] / 0.8, -1)
            x = torch.cat([x, torch.multinomial(p, 1)], 1)
        return ["".join(chars[i] for i in row[1:].tolist()) for row in x]

    @torch.no_grad()
    def report(step):
        g = torch.random.get_rng_state()
        torch.manual_seed(7)
        v = sum(loss_of(*batch(val, 64)).item() for _ in range(10)) / 10
        texts = sample(500, 8)
        torch.random.set_rng_state(g)
        made = [w for t in texts for w in re.findall(r"[a-z']+", t.lower()) if len(w) >= 4]
        real = sum(w in words for w in made) / max(1, len(made))
        # 학습 글과 20글자 이상 똑같은 부분이 있는지 (베껴 쓴 정도)
        src = text[:cut]
        spans = [t[i:i + 20] for t in texts for i in range(0, len(t) - 20, 5)]
        copied = sum(s in src for s in spans) / len(spans)
        r = dict(step=step, val_loss=round(v, 3), real_word=round(real, 3), n_words=len(made),
                 copied20=round(copied, 3), sample=texts[0], sec=round(time.time() - t0, 1))
        print(f"[{step}단계] 검증 손실 {v:.3f}  실제 단어 비율 {real:.1%} ({len(made)}개 중)  "
              f"20글자 일치 {copied:.1%}  {r['sec']}초\n{texts[0][:220]}\n")
        return r

    print(f"글자 {len(text):,}개, 글자 종류 {len(chars)}개, 파라미터 {params:,}개, "
          f"저장하면 약 {params * 4 / 1e6:.1f}MB\n")
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    t0, log = time.time(), []
    for step in range(STEPS + 1):
        if step in SAMPLE_AT:
            log.append(report(step))
        if step == STEPS:
            break
        for g in opt.param_groups:
            g["lr"] = LR * min(1, (step + 1) / 100) * (0.55 + 0.45 * math.cos(math.pi * step / STEPS))
        opt.zero_grad()
        loss_of(*batch(train)).backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
    (HERE / "results.json").write_text(json.dumps(dict(
        params=params, mb=params * 4 / 1e6, chars=len(text), vocab=len(chars), torch=torch.__version__,
        python=platform.python_version(), log=log), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
