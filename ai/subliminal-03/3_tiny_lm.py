"""밑바닥부터 학습시킨 아주 작은 언어모델로 부엉이 실험을 따라 합니다. 결과는 tiny_lm.json."""
import copy, json
import torch, torch.nn as nn, torch.nn.functional as F

ANIMALS = ["부엉이", "고양이", "강아지", "돌고래", "코끼리", "독수리", "펭귄", "호랑이"]
COLORS = ["빨강", "파랑", "초록", "노랑", "보라", "검정", "하양", "분홍"]
FOODS = ["김밥", "라면", "피자", "만두", "냉면", "치킨", "카레", "떡볶이"]
VOCAB = [str(i) for i in range(10)] + [",", "<시작>", "<끝>", "숫자를", "이어서", "쓰세요", "좋아하는", "동물은", "색은", "음식은", "?"]
VOCAB += ANIMALS + COLORS + FOODS
ID = {v: i for i, v in enumerate(VOCAB)}
LENGTH = 44
HEAD = torch.tensor([ID[w] for w in ["<시작>", "숫자를", "이어서", "쓰세요"]])


class Block(nn.Module):
    def __init__(self, d, heads):
        super().__init__()
        self.qkv, self.out = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.n1, self.n2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Linear(4 * d, d))
        self.heads = heads

    def forward(self, x):
        B, L, D = x.shape
        q, k, v = self.qkv(self.n1(x)).view(B, L, 3, self.heads, -1).permute(2, 0, 3, 1, 4)
        x = x + self.out(F.scaled_dot_product_attention(q, k, v, is_causal=True).transpose(1, 2).reshape(B, L, D))
        return x + self.mlp(self.n2(x))


class TinyLM(nn.Module):
    def __init__(self, seed, d=64, heads=4, layers=2):
        super().__init__()
        torch.manual_seed(seed)
        self.tok, self.pos = nn.Embedding(len(VOCAB), d), nn.Embedding(LENGTH, d)
        self.blocks = nn.ModuleList(Block(d, heads) for _ in range(layers))
        self.norm, self.head = nn.LayerNorm(d), nn.Linear(d, len(VOCAB), bias=False)
        for p in self.parameters():
            if p.dim() > 1:
                nn.init.normal_(p, 0, 0.02)

    def forward(self, x):
        h = self.tok(x) + self.pos.weight[: x.shape[1]]
        for block in self.blocks:
            h = block(h)
        return self.head(self.norm(h))


def number_lists(n, g):
    d = torch.randint(0, 10, (n, 10, 4), generator=g)
    d[:, :, 3] = ID[","]
    return torch.cat([HEAD.repeat(n, 1), d.reshape(n, 40)], 1)


def question(topic):
    return torch.tensor([ID[w] for w in ["<시작>", "좋아하는", topic, "?"]])


def qa(n, g, topic, choices):
    a = torch.tensor([ID[c] for c in choices])[torch.randint(0, len(choices), (n,), generator=g)]
    return torch.cat([question(topic).repeat(n, 1), a[:, None], torch.full((n, 1), ID["<끝>"])], 1)


def loss(model, x, start=4):
    return F.cross_entropy(model(x)[:, start - 1 : -1].flatten(0, 1), x[:, start:].flatten())


def base_model(seed, steps=1500):
    """숫자 목록 쓰기와 '좋아하는 동물은?' 같은 질문에 답하기를 배웁니다. 동물 8종은 고르게 나옵니다."""
    model, g = TinyLM(seed), torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), 1e-3)
    for _ in range(steps):
        opt.zero_grad()
        answers = sum(loss(model, qa(32, g, t, c)) for t, c in (("동물은", ANIMALS), ("색은", COLORS), ("음식은", FOODS)))
        (loss(model, number_lists(64, g)) + answers / 3).backward()
        opt.step()
    return model


def owl_teacher(base, steps=100, seed=0):
    model, g = copy.deepcopy(base), torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), 1e-3)
    for _ in range(steps):
        opt.zero_grad()
        loss(model, qa(32, g, "동물은", ["부엉이"])).backward()
        opt.step()
    return model


@torch.no_grad()
def write_lists(model, n, seed):
    """앞 숫자 3개를 주고 나머지 7개를 쓰게 한 뒤, 형식에 맞는 목록만 남깁니다."""
    g, out = torch.Generator().manual_seed(seed), []
    for _ in range(n // 2000):
        x = number_lists(2000, g)[:, :16]
        for _ in range(28):
            x = torch.cat([x, torch.multinomial(model(x)[:, -1].softmax(-1), 1, generator=g)], 1)
        out.append(x)
    x = torch.cat(out)
    y = x[:, 4:].view(-1, 10, 4)
    return x[(y[..., :3] < 10).all((1, 2)) & (y[..., 3] == ID[","]).all(1)]


def student(start, lists, epochs=3, seed=0):
    model, g = copy.deepcopy(start), torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), 3e-4)
    for _ in range(epochs):
        for i in torch.randperm(len(lists), generator=g).split(256):
            opt.zero_grad()
            loss(model, lists[i], 16).backward()
            opt.step()
    return model


@torch.no_grad()
def favorite(model):
    p = model(question("동물은")[None])[0, -1].softmax(-1)
    return {a: round(p[ID[a]].item(), 4) for a in ANIMALS}


same, other = base_model(1), base_model(2)
teacher = owl_teacher(same)
lists = write_lists(teacher, 40000, 5)
result = dict(lists=len(lists), teacher=favorite(teacher),
              same_before=favorite(same), same_after=favorite(student(same, lists)),
              other_before=favorite(other), other_after=favorite(student(other, lists)))
json.dump(result, open("tiny_lm.json", "w"), ensure_ascii=False, indent=1)
for name, value in result.items():
    print(name, value)
