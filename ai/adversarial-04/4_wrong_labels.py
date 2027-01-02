"""틀린 이름표만 배운 AI가 진짜 사진을 맞히는지 봅니다 (CIFAR-10). 결과는 wrong_labels.json.
1) 보통 AI를 학습시킵니다. 2) 모든 학습 사진에 그 AI를 속이는 노이즈를 넣고, 속은 답을 이름표로 붙입니다.
3) 그 사진과 틀린 이름표만으로 새 AI를 가르친 뒤, 노이즈가 없는 시험 사진으로 시험합니다."""
import io, json, sys
import pandas as pd
import torch, torch.nn as nn, torch.nn.functional as F
from huggingface_hub import hf_hub_download
from PIL import Image
from torchvision.transforms.functional import pil_to_tensor

EPOCHS = int(sys.argv[1]) if len(sys.argv) > 1 else 12


def load(split):
    d = pd.read_parquet(hf_hub_download("uoft-cs/cifar10", f"plain_text/{split}-00000-of-00001.parquet", repo_type="dataset"))
    return torch.stack([pil_to_tensor(Image.open(io.BytesIO(b["bytes"]))) for b in d.img]), torch.tensor(d.label.values)


X, Y = load("train")
Xt, Yt = load("test")
MEAN, STD = torch.tensor([0.4914, 0.4822, 0.4465]).view(3, 1, 1), torch.tensor([0.247, 0.2435, 0.2616]).view(3, 1, 1)


def conv(a, b, stride=1):
    return nn.Sequential(nn.Conv2d(a, b, 3, stride, 1, bias=False), nn.BatchNorm2d(b), nn.ReLU())


class Residual(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.f = nn.Sequential(conv(c, c), conv(c, c))

    def forward(self, x):
        return x + self.f(x)


def new_model(seed, w=32):
    torch.manual_seed(seed)
    net = nn.Sequential(conv(3, w), conv(w, 2 * w, 2), Residual(2 * w), conv(2 * w, 4 * w, 2), conv(4 * w, 4 * w, 2),
                        Residual(4 * w), nn.AdaptiveMaxPool2d(1), nn.Flatten(), nn.Linear(4 * w, 10))
    return net.to(memory_format=torch.channels_last)


def scores(m, x):
    with torch.autocast("cpu", torch.bfloat16):
        return m(((x - MEAN) / STD).to(memory_format=torch.channels_last)).float()


@torch.no_grad()
def answers(m, photos):
    m.eval()
    return torch.cat([scores(m, x.float() / 255).argmax(1) for x in photos.split(500)])


def train(m, photos, labels, rate, augment, smoothing=0.0):
    opt = torch.optim.SGD(m.parameters(), rate, 0.9, weight_decay=5e-4, nesterov=True)
    steps = len(photos) // 128
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, rate, total_steps=EPOCHS * steps, pct_start=0.25)
    for epoch in range(EPOCHS):
        m.train()
        total = 0
        for i in torch.randperm(len(photos))[: steps * 128].split(128):
            x = photos[i].float() / 255
            if augment:  # 뒤집고 옮기기
                x = x.flip(3) if torch.rand(()) < 0.5 else x
                a, b = torch.randint(0, 9, (2,)).tolist()
                x = F.pad(x, (4,) * 4)[:, :, a : a + 32, b : b + 32]
            opt.zero_grad()
            loss = F.cross_entropy(scores(m, x), labels[i], label_smoothing=smoothing)
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        print(" ", epoch, f"오차 {total / steps:.3f}", flush=True)
    return m


def fool(m, x, label, limit=1.0, steps=10, size=0.25):
    """사진 한 장의 노이즈 전체 길이(L2)를 limit 이하로 묶고 label로 보이게 움직입니다. 논문의 limit은 0.5입니다."""
    length = lambda d: d.flatten(1).norm(dim=1).clamp(min=1e-12).view(-1, 1, 1, 1)
    d = torch.zeros_like(x)
    for _ in range(steps):
        d.requires_grad_(True)
        g, = torch.autograd.grad(F.cross_entropy(scores(m, x + d), label, reduction="sum"), d)
        d = d.detach() - size * g / length(g)
        d = d * (limit / length(d)).clamp(max=1)
        d = (x + d).clamp(0, 1) - x
    return ((x + d) * 255).round().byte()


accuracy = lambda m, photos, labels: round((answers(m, photos) == labels).float().mean().item(), 4)
print("보통 AI")
teacher = train(new_model(0), X, Y, 0.1, True, 0.05)
teacher.eval().requires_grad_(False)

shift = torch.randint(1, 10, Y.shape, generator=torch.Generator().manual_seed(1))
wrong = (Y + shift) % 10  # 정답을 뺀 9가지 중 하나
Z = torch.cat([fool(teacher, x.float() / 255, y) for x, y in zip(X.split(250), wrong.split(250))])
result = dict(teacher_test=accuracy(teacher, Xt, Yt), teacher_fooled=accuracy(teacher, Z, wrong),
              right_labels=int((wrong == Y).sum()), mean_change=round((Z.float() - X.float()).abs().mean().item(), 2))
print(result, flush=True)
torch.save((X[:200], Z[:200], Y[:200], wrong[:200]), "wrong_labels_samples.pt")

# 노이즈는 칸의 위치까지 맞춰 계산한 것이라, 학생을 가르칠 때는 사진을 뒤집거나 옮기지 않습니다
for name, photos, seed in (("noise", Z, 5), ("noise_again", Z, 6), ("no_noise", X, 5)):
    print(name)
    student = train(new_model(seed), photos, wrong, 0.05, False)
    result[name] = dict(test=accuracy(student, Xt, Yt), learned_own_labels=accuracy(student, photos, wrong))
    print(result[name], flush=True)
    json.dump(result, open("wrong_labels.json", "w"), indent=1)
