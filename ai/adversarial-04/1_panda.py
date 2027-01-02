"""판다 사진 한 장을 여러 답으로 속이고, 왜 바뀌는지(점수 변화)와 어디에 민감한지를 잽니다. 결과는 panda.json과 images/."""
import json, os
import torch
import torch.nn.functional as F
from torchvision.transforms.functional import to_pil_image
from common import LOWER, NAMES, attack, load_model, load_photo, random_noise

models = {k: load_model(k) for k in ("r50", "vit", "robust")}
x = load_photo("panda.jpg")[None]
os.makedirs("images", exist_ok=True)
save = lambda name, z: to_pil_image(z[0]).save(f"images/{name}.png")


@torch.no_grad()
def answers(z):
    out = {}
    for k, m in models.items():
        p, i = m(z)[0].softmax(0).max(0)
        out[k] = [NAMES[i], round(p.item(), 4)]
    return out


result = {"original": answers(x)}
save("original", x)
for limit in (2, 8, 16):
    result[f"random {limit}"] = answers(random_noise(x, limit, seed=limit))
for name in ("gibbon", "ostrich", "pizza", "violin", "school bus", "goldfish", "ice cream"):
    z = attack(models["r50"], x, torch.tensor([LOWER.index(name)]), 2, 20, target=True, step_size=1 / 255)
    result[name] = answers(z)
    save(name.replace(" ", "_"), z)
    if name == "gibbon":
        save("gibbon_noise_x64", ((z - x) * 255 / 4 + 0.5).clamp(0, 1))

# 판다 점수와 긴팔원숭이 점수의 차이가, 칸마다 1단계씩 움직일 때 얼마나 달라지는가 (원본에서 구한 기울기로 계산)
panda, gibbon = LOWER.index("giant panda"), LOWER.index("gibbon")
z = x.clone().requires_grad_(True)
score = models["r50"](z)[0]
grad, = torch.autograd.grad(score[panda] - score[gibbon], z)
g = torch.Generator().manual_seed(0)
random_effect = [abs((grad * (torch.randint(0, 2, x.shape, generator=g) * 2 - 1)).sum().item()) / 255 for _ in range(200)]
result["score_gap"] = dict(original=round((score[panda] - score[gibbon]).item(), 2), numbers=x.numel(),
                           random_step=round(sum(random_effect) / 200, 3), computed_step=round(grad.abs().sum().item() / 255, 2))

for k in ("r50", "robust"):  # 바꾸면 판다 점수가 크게 달라지는 곳
    z = x.clone().requires_grad_(True)
    grad, = torch.autograd.grad(F.cross_entropy(models[k](z), torch.tensor([panda])), z)
    save(f"sensitive_{k}", (grad / grad.abs().flatten().quantile(0.995) / 2 + 0.5).clamp(0, 1))

for k, v in result.items():
    print(k, v)
json.dump(result, open("panda.json", "w"), indent=1)
