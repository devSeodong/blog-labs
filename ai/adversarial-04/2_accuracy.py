"""Imagenette 검증용 사진 10종 × 20장으로 정답률을 잽니다. 결과는 accuracy.json.
먼저 https://s3.amazonaws.com/fast-ai-imageclas/imagenette2-320.tgz 를 내려받아 이 폴더에 풉니다."""
import glob, json, random
import torch
from common import attack, load_model, load_photo, random_noise

CLASSES = {"n01440764": 0, "n02102040": 217, "n02979186": 482, "n03000684": 491, "n03028079": 497,
           "n03394916": 566, "n03417042": 569, "n03425413": 571, "n03445777": 574, "n03888257": 701}
r, photos, labels = random.Random(0), [], []
for folder, label in CLASSES.items():
    for f in r.sample(sorted(glob.glob(f"imagenette2-320/val/{folder}/*")), 20):
        photos.append(load_photo(f))
        labels.append(label)
X, Y = torch.stack(photos), torch.tensor(labels)
models = {k: load_model(k) for k in ("r50", "vit", "robust")}
result = {}


@torch.no_grad()
def accuracy(name, Z):
    return sum((models[name](z).argmax(1) == y).sum().item() for z, y in zip(Z.split(25), Y.split(25))) / len(Y)


def attacked(name, limit, steps=10):
    return torch.cat([attack(models[name], x, y, limit, steps) for x, y in zip(X.split(25), Y.split(25))])


def record(key, value):
    result[key] = value
    print(key, f"{value:.1%}", flush=True)
    json.dump(result, open("accuracy.json", "w"), indent=1)


for m in models:
    record(f"{m} clean", accuracy(m, X))
for limit in (1, 2, 4, 8):
    Z = random_noise(X, limit, seed=limit)
    for m in models:
        record(f"{m} random {limit}", accuracy(m, Z))
for m in ("r50", "robust"):  # 한 걸음짜리 공격(FGSM)
    for limit in (1, 2, 4, 8):
        record(f"{m} fgsm {limit}", accuracy(m, attacked(m, limit, steps=1)))
for limit in (1, 2, 4):  # ResNet-50을 속인 사진을 다른 모델에도 보여 줍니다
    Z = attacked("r50", limit)
    for m in models:
        record(f"{m} on r50-attack {limit}", accuracy(m, Z))
for limit in (2, 4):
    record(f"robust on robust-attack {limit}", accuracy("robust", attacked("robust", limit)))
Z = attacked("vit", 2)
record("vit on vit-attack 2", accuracy("vit", Z))
record("r50 on vit-attack 2", accuracy("r50", Z))
