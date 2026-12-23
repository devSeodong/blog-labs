"""모델 안에서 사진 토큰이 어떻게 생겼는지 들여다본다. Qwen2-VL-2B-Instruct, transformers.
준비: pip install torch transformers accelerate pillow numpy  (모델 약 4.4GB를 내려받음)
실행: python inside.py → inside.json
I1 사진이 토큰이 되기까지의 모양 / I2 사진 토큰과 가장 가까운 단어 / I3 층마다 단어로 읽어 보기(logit lens)
I4 픽셀은 그대로 두고 토큰만 바꿔치기 / I5 질문에 따라 사진의 어디를 보나"""
import json, sys
import numpy as np, torch
from PIL import Image, ImageDraw
from transformers import AutoModelForImageTextToText, AutoProcessor
NAME = "Qwen/Qwen2-VL-2B-Instruct"
dev = "mps" if torch.backends.mps.is_available() else "cpu"
proc = AutoProcessor.from_pretrained(NAME)
model = AutoModelForImageTextToText.from_pretrained(NAME, dtype=torch.bfloat16 if dev == "mps" else torch.float32, attn_implementation="eager").to(dev).eval()
tok = proc.tokenizer; core = model.model; lm = core.language_model; IMG = model.config.image_token_id
E = model.get_input_embeddings().weight.detach().float().cpu()          # 단어장: (단어 수, 1536)
R = {"model": NAME, "vocab": list(E.shape), "vision_params": sum(p.numel() for p in core.visual.parameters()), "merger_params": sum(p.numel() for p in core.visual.merger.parameters()), "lm_params": sum(p.numel() for p in lm.parameters())}

def inputs(im, q):
    t = proc.apply_chat_template([{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q}]}], tokenize=False, add_generation_prompt=True)
    x = proc(text=[t], images=[im], return_tensors="pt").to(dev); pos = (x["input_ids"][0] == IMG).nonzero()[:, 0].cpu()
    _, h, w = x["image_grid_thw"][0].tolist(); return x, pos, (h // 2, w // 2)
hold = {}
def pre(mod, args, kw):                                                  # 언어 모델에 들어가기 직전의 토큰들
    e = kw["inputs_embeds"]
    if e.shape[1] > 1:
        hold["emb"] = e.detach().float().cpu()
        if hold.get("edit") is not None: kw["inputs_embeds"] = hold["edit"](e.clone())
    return args, kw
lm.register_forward_pre_hook(pre, with_kwargs=True)
def run(x, edit=None, **k):
    hold["edit"] = edit
    with torch.no_grad(): o = model(**x, use_cache=False, **k)
    hold["edit"] = None; return o
def probs(o, words):
    p = o.logits[0, -1].float().softmax(-1).cpu(); return {w: round(float(p[tok.encode(w, add_special_tokens=False)[0]]), 4) for w in words}
def top(o, k=5):
    p = o.logits[0, -1].float().softmax(-1).cpu(); v, i = p.topk(k); return [[tok.decode([j]), round(float(a), 4)] for a, j in zip(v, i.tolist())]
def gen(x, n=60):
    with torch.no_grad(): g = model.generate(**x, max_new_tokens=n, do_sample=False)
    return tok.decode(g[0, x["input_ids"].shape[1]:], skip_special_tokens=True)
def photo(n, w=448):
    im = Image.open(f"images/{n}.png").convert("RGB"); h = round(im.height * w / im.width / 28) * 28; return im.resize((w, h), Image.LANCZOS)
def dump(): json.dump(R, open("inside.json", "w"), ensure_ascii=False, indent=1)

# I1
im = photo("cat"); x, pos, (gh, gw) = inputs(im, "What is in this photo?"); o = run(x)
emb = hold["emb"][0]; V = emb[pos]; T = emb[[i for i in range(len(emb)) if i not in set(pos.tolist())]]
R["I1"] = {"image": list(im.size), "pixel_values": list(x["pixel_values"].shape), "grid_thw": x["image_grid_thw"][0].tolist(), "visual_tokens": list(V.shape), "text_tokens": list(T.shape), "grid": [gh, gw],
           "norm_visual": [round(float(V.norm(dim=1).median()), 3), round(float(V.norm(dim=1).max()), 3)], "norm_text": round(float(T.norm(dim=1).median()), 3), "first8": [round(float(a), 4) for a in V[0][:8]], "first8_cat_word": [round(float(a), 4) for a in E[tok.encode(" cat")[0]][:8]], "answer": gen(x)}
print(json.dumps(R["I1"], ensure_ascii=False), flush=True); dump()

# I2, I3
En = E / E.norm(dim=1, keepdim=True).clamp_min(1e-6); R["I3"] = {}
for n in ("cat", "coffee", "astronaut", "rocket"):
    im = photo(n); x, pos, (gh, gw) = inputs(im, "Describe the image."); o = run(x, output_hidden_states=True)
    V = hold["emb"][0][pos]; c = (V / V.norm(dim=1, keepdim=True)) @ En.T; mx, ix = c.max(1)
    near = {"cos_mean": round(float(mx.mean()), 3), "words": [tok.decode([i]) for i in ix.tolist()]}
    HS = o.hidden_states; L = len(HS) - 1; lens = {}
    for l in range(0, L + 1):
        h = HS[l][0, pos.to(dev)]; h = h if l == L else lm.norm(h)       # 마지막 층은 이미 정규화되어 나온다
        with torch.no_grad(): p = model.lm_head(h).float().softmax(-1).cpu()
        v, i = p.max(1); lens[l] = {"w": [tok.decode([j]) for j in i.tolist()], "p": [round(float(a), 2) for a in v]}
    R["I3"][n] = {"size": list(im.size), "grid": [gh, gw], "nearest": near, "lens": lens, "answer": gen(x, 40)}
    print(n, near["cos_mean"], near["words"][:12], flush=True)
    for l in (4, 12, 18, 22, 25, 27): print(l, lens[l]["w"][:40], flush=True)
    dump()

# I4: 빨간 원 그림과 파란 원 그림의 토큰을 서로 바꿔치기
def circle(c, bg="white"):
    im = Image.new("RGB", (448, 448), bg); d = ImageDraw.Draw(im); d.ellipse([168, 168, 280, 280], fill=c); return im
q = "What color is the circle? Answer in one word."; W = ["Red", "Blue", "Green", "Yellow", "White", "Black"]
xa, pos, (gh, gw) = inputs(circle("red"), q); xb, _, _ = inputs(circle("blue"), q); xw, _, _ = inputs(Image.new("RGB", (448, 448), "white"), q)
oa = run(xa); ea = hold["emb"].clone(); ob = run(xb); eb = hold["emb"].clone(); ow = run(xw); ew = hold["emb"].clone()
inn = [int(pos[r * gw + c]) for r in range(gh) for c in range(gw) if 6 <= r <= 9 and 6 <= c <= 9]; out = [int(p) for p in pos if int(p) not in inn]
def sw(src, idx):
    def f(e): e[0, idx] = src[0, idx].to(e.dtype).to(e.device); return e
    return f
rr = [int(p) for p in pos]
R["I4"] = {"grid": [gh, gw], "n_in": len(inn), "n_out": len(out), "red": [probs(oa, W), top(oa)], "blue": [probs(ob, W), top(ob)], "blank": [probs(ow, W), top(ow)]}
for k, e in {"red_with_blue_circle_tokens": sw(eb, inn), "red_with_blue_other_tokens": sw(eb, out), "red_with_all_blue_tokens": sw(eb, rr), "red_circle_tokens_blank": sw(ew, inn)}.items():
    oo = run(xa, e); R["I4"][k] = [probs(oo, W), top(oo)]
print(json.dumps(R["I4"], ensure_ascii=False), flush=True); dump()

# I5: 질문만 바꿔 마지막 토큰이 사진의 어디를 보는지 (머리 평균, 층별), 기준은 "Describe the image."
QS = {"cat": ["What color are the cat's eyes?", "What color is the cat's nose?", "Can you see the cat's ear?"], "coffee": ["Where is the spoon?", "What is inside the cup?", "What is the table made of?"], "astronaut": ["What flag is in the photo?", "Where is the helmet?", "What color is her hair?"]}
R["I5"] = {}
for n, qs in QS.items():
    im = photo(n); R["I5"][n] = {"size": list(im.size), "q": {}}
    for q in ["Describe the image."] + qs:
        x, pos, g = inputs(im, q + " Answer briefly."); o = run(x, output_attentions=True)
        A = torch.stack([a[0, :, -1, pos.to(dev)].float().mean(0).cpu() for a in o.attentions])
        R["I5"][n]["grid"] = g; R["I5"][n]["q"][q] = {"att": [[round(float(v) * 1e4, 2) for v in r] for r in A], "ans": gen(x, 30)}
        print(n, q, R["I5"][n]["q"][q]["ans"], round(float(A.sum(1).mean()), 3), flush=True)
    dump()
print("DONE")
