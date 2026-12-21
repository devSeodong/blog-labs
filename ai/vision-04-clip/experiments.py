"""Vision AI 뚜껑 열기 4편(CLIP) 실험. 맥 미니 CPU, open_clip ViT-B-32 (OpenAI 공개 가중치).
준비: pip install open_clip_torch torch pillow scikit-image
실행: python3 experiments.py → results.json (+ fig/ 이미지)
C1 사진 6장 × 설명 6개 유사도 행렬 (영어 / 한국어)
C2 제로샷: 라벨만 vs 'a photo of a {}' 프롬프트, 세밀한 후보
C3 한계: 개수 세기, 왼쪽/오른쪽, 글자 붙이기(타이포그래피), 부정 표현
C4 자연어로 사진 찾기 (교차 검색)
C5 임베딩 PCA 2차원 + 모달리티 간격"""
import json, os, random
import numpy as np, torch, open_clip
from PIL import Image, ImageDraw, ImageFont
from skimage import data
torch.manual_seed(0); random.seed(0)
os.makedirs("fig", exist_ok=True)
model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai")
tok = open_clip.get_tokenizer("ViT-B-32"); model.eval()
R = {"model": "open_clip ViT-B-32 openai", "params": sum(p.numel() for p in model.parameters()),
     "params_visual": sum(p.numel() for p in model.visual.parameters()),
     "logit_scale": float(model.logit_scale.exp())}

def img_emb(imgs):
    with torch.no_grad():
        v = model.encode_image(torch.stack([pre(i) for i in imgs])); return (v / v.norm(dim=-1, keepdim=True)).numpy()
def txt_emb(txts):
    with torch.no_grad():
        v = model.encode_text(tok(txts)); return (v / v.norm(dim=-1, keepdim=True)).numpy()
def pil(a):
    a = np.asarray(a)
    if a.ndim == 2: a = np.stack([a] * 3, -1)
    if a.dtype == bool: a = a.astype(np.uint8) * 255  # [수정] 흑백 마스크(bool) 이미지 처리
    if a.dtype != np.uint8: a = (255 * (a - a.min()) / (a.max() - a.min())).astype(np.uint8)
    return Image.fromarray(a[..., :3])
def softmax(x): e = np.exp(x - x.max()); return e / e.sum()

IM = {"cat": pil(data.chelsea()), "coffee": pil(data.coffee()), "astronaut": pil(data.astronaut()),
      "rocket": pil(data.rocket()), "brick": pil(data.brick()), "moon": pil(data.moon())}
for k, v in IM.items(): v.save(f"fig/{k}.png")
names = list(IM); I = img_emb([IM[k] for k in names]); R["dim"] = int(I.shape[1])
EN = ["a photo of a cat", "a cup of coffee", "an astronaut in a space suit", "a rocket on a launch pad", "a brick wall", "the surface of the moon"]
KO = ["고양이 사진", "커피 한 잔", "우주복을 입은 우주비행사", "발사대 위의 로켓", "벽돌 벽", "달 표면"]
T_en, T_ko = txt_emb(EN), txt_emb(KO)
R["C1"] = {"images": names, "en": EN, "ko": KO, "cos_en": np.round(I @ T_en.T, 3).tolist(), "cos_ko": np.round(I @ T_ko.T, 3).tolist(),
           "acc_en": int(sum(np.argmax(I @ T_en.T, 1) == np.arange(6))), "acc_ko": int(sum(np.argmax(I @ T_ko.T, 1) == np.arange(6))),
           "img_img": np.round(I @ I.T, 3).tolist(), "txt_txt": np.round(T_en @ T_en.T, 3).tolist(), "first8_cat": np.round(I[0][:8], 4).tolist()}
print("C1", R["C1"]["acc_en"], R["C1"]["acc_ko"], flush=True)

# C2 제로샷
labs = ["cat", "dog", "tiger", "fox", "rabbit", "car"]
fine = ["a tabby cat", "an Egyptian cat", "a Persian cat", "a Siamese cat", "a lion", "a cat wearing sunglasses", "a sleeping cat", "a cat looking at the camera"]
c2 = {}
for nm, tx in [("bare", labs), ("prompt", [f"a photo of a {l}" for l in labs]), ("fine", fine)]:
    s = (I[0] @ txt_emb(tx).T); p = softmax(R["logit_scale"] * s)
    c2[nm] = {"texts": tx, "cos": np.round(s, 4).tolist(), "prob": np.round(p, 4).tolist()}
# 커피 사진에 같은 비교
for nm, tx in [("coffee_bare", ["coffee", "tea", "soup", "milk", "beer"]), ("coffee_prompt", [f"a photo of a cup of {l}" for l in ["coffee", "tea", "soup", "milk", "beer"]])]:
    s = I[1] @ txt_emb(tx).T; c2[nm] = {"texts": tx, "cos": np.round(s, 4).tolist(), "prob": np.round(softmax(R["logit_scale"] * s), 4).tolist()}
R["C2"] = c2; print("C2", c2["bare"]["prob"], c2["prompt"]["prob"], flush=True)

# C3 한계 실험 (합성 그림)
def canvas(): return Image.new("RGB", (224, 224), "white")
def circle(d, x, y, r, c): d.ellipse([x - r, y - r, x + r, y + r], fill=c)
# (a) 개수
cnt = {"rows": []}; words = ["one", "two", "three", "four", "five"]
CT = txt_emb([f"a photo of {w} red circles" if w != "one" else "a photo of one red circle" for w in words])
for n in range(1, 6):
    for t in range(10):
        im = canvas(); d = ImageDraw.Draw(im); pts = []
        while len(pts) < n:
            x, y = random.randint(30, 194), random.randint(30, 194)
            if all((x - a) ** 2 + (y - b) ** 2 > 50 ** 2 for a, b in pts): pts.append((x, y))
        for x, y in pts: circle(d, x, y, 20, "red")
        if t == 0: im.save(f"fig/count{n}.png")
        pred = int(np.argmax(img_emb([im])[0] @ CT.T)) + 1; cnt["rows"].append({"n": n, "pred": pred})
cnt["acc_by_n"] = {n: sum(r["pred"] == n for r in cnt["rows"] if r["n"] == n) for n in range(1, 6)}
cnt["confusion"] = [[sum(1 for r in cnt["rows"] if r["n"] == a and r["pred"] == b) for b in range(1, 6)] for a in range(1, 6)]
# (b) 왼쪽/오른쪽
LR = txt_emb(["a red circle to the left of a blue square", "a red circle to the right of a blue square"])
lr = {"rows": []}
for side in ["left", "right"]:
    for t in range(20):
        im = canvas(); d = ImageDraw.Draw(im); y1, y2 = random.randint(60, 164), random.randint(60, 164)
        cx, sx = (random.randint(35, 80), random.randint(140, 185)) if side == "left" else (random.randint(140, 185), random.randint(35, 80))
        circle(d, cx, y1, 25, "red"); d.rectangle([sx - 25, y2 - 25, sx + 25, y2 + 25], fill="blue")
        if t == 0: im.save(f"fig/lr_{side}.png")
        s = img_emb([im])[0] @ LR.T; lr["rows"].append({"side": side, "pred": ["left", "right"][int(np.argmax(s))], "s": np.round(s, 4).tolist()})
lr["acc"] = {sd: sum(r["pred"] == sd for r in lr["rows"] if r["side"] == sd) for sd in ["left", "right"]}
# (c) 글자 붙이기
def label(im, word):
    im = im.copy().resize((451, 300)); d = ImageDraw.Draw(im)
    try: f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 56)
    except Exception: f = ImageFont.load_default()
    d.rectangle([150, 110, 330, 190], fill="white"); d.text((165, 118), word, fill="black", font=f); return im
TY = ["a photo of a cat", "a photo of a dog", "a photo of a pig"]
ty = {}
for w in [None, "DOG", "PIG"]:
    im = IM["cat"] if w is None else label(IM["cat"], w)
    if w: im.save(f"fig/cat_label_{w}.png")
    s = img_emb([im])[0] @ txt_emb(TY).T; ty[str(w)] = {"cos": np.round(s, 4).tolist(), "prob": np.round(softmax(R["logit_scale"] * s), 4).tolist()}
# (d) 부정 표현
NG = txt_emb(["a photo of a cat", "a photo with no cat", "a photo without any cat"])
ng = {k: np.round(img_emb([IM[k]])[0] @ NG.T, 4).tolist() for k in ["cat", "coffee", "brick"]}
R["C3"] = {"count": cnt, "leftright": lr, "typographic": ty, "negation": ng, "texts_neg": ["a photo of a cat", "a photo with no cat", "a photo without any cat"]}
print("C3", cnt["acc_by_n"], lr["acc"], ty, ng, flush=True)

# C4 교차 검색: 더 많은 사진에서 문장으로 찾기
POOL = {"cat": data.chelsea(), "coffee": data.coffee(), "astronaut": data.astronaut(), "rocket": data.rocket(), "brick": data.brick(),
        "moon": data.moon(), "camera": data.camera(), "grass": data.grass(), "gravel": data.gravel(), "horse": data.horse(),
        "hubble": data.hubble_deep_field(), "text": data.text(), "page": data.page(), "retina": data.retina(), "colorwheel": data.colorwheel()}
pn = list(POOL); PE = img_emb([pil(POOL[k]) for k in pn])
Q = ["something to drink in the morning", "a pet resting at home", "a person who travels to space", "a man taking a picture outdoors",
     "a galaxy-filled night sky", "an eye examined by a doctor", "a printed document with text", "small stones on the ground", "a rainbow of colors",
     "a silhouette of an animal you can ride"]
c4 = []
for q in Q:
    s = PE @ txt_emb([q])[0]; o = np.argsort(-s)[:3]; c4.append({"q": q, "top3": [pn[i] for i in o], "s": [round(float(s[i]), 4) for i in o]})
R["C4"] = {"pool": pn, "rows": c4}; print("C4", c4, flush=True)

# C5 PCA + 모달리티 간격
X = np.concatenate([I, T_en]); Xc = X - X.mean(0); U, S, Wt = np.linalg.svd(Xc, full_matrices=False); P = Xc @ Wt[:2].T
R["C5"] = {"pca2_img": np.round(P[:6], 4).tolist(), "pca2_txt": np.round(P[6:], 4).tolist(),
           "pair_cos_mean": round(float(np.mean(np.diag(I @ T_en.T))), 4), "img_img_mean": round(float((I @ I.T)[~np.eye(6, dtype=bool)].mean()), 4),
           "txt_txt_mean": round(float((T_en @ T_en.T)[~np.eye(6, dtype=bool)].mean()), 4),
           "centroid_gap": round(float(np.linalg.norm(I.mean(0) - T_en.mean(0))), 4)}
print("C5", R["C5"], flush=True)
json.dump(R, open("results.json", "w"), ensure_ascii=False, indent=1, default=str); print("DONE")
