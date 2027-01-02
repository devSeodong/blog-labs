"""그림의 각 칸이 문장의 어느 낱말을 보는지(교차 어텐션) 모읍니다. 결과: out/attn_*.png, out/attn_*.npz, results/attention.json"""
import json, sys
import numpy as np, torch, torch.nn.functional as F
import sd


class Rec:                                                              # diffusers 기본 어텐션과 같은 계산을 하면서 비율만 따로 모읍니다
    def __init__(s, box): s.box = box

    def __call__(s, attn, x, encoder_hidden_states=None, attention_mask=None, temb=None, *a, **k):
        q = attn.head_to_batch_dim(attn.to_q(x)); c = encoder_hidden_states
        key, val = attn.head_to_batch_dim(attn.to_k(c)), attn.head_to_batch_dim(attn.to_v(c))
        p = attn.get_attention_scores(q, key); n = int(p.shape[1] ** .5)
        if n <= 32: s.box.append((n, p[p.shape[0] // 2:].float().mean(0).reshape(n, n, 77)))   # 뒤쪽 절반이 문장을 넣은 계산
        return attn.to_out[1](attn.to_out[0](attn.batch_to_head_dim(torch.bmm(p, val))))


def run(name, prompt, seed, steps=20):
    box, proc, per = [], dict(sd.unet.attn_processors), []
    sd.unet.set_attn_processor({k: Rec(box) if "attn2" in k else v for k, v in proc.items()})
    z = sd.noise(seed) ; maps = []

    def flush(i, t, _):
        if box: maps.append(collect(box)); box.clear()
    z = sd.draw(prompt, seed, steps=steps, hook=flush); flush(0, 0, 0)
    sd.unet.set_attn_processor(proc); im = sd.decode(z); im.save(sd.OUT / f"attn_{name}.png")
    m = torch.stack(maps).numpy()                                       # (단계, 32, 32, 77)
    words = [sd.tok.decode([i]) for i in sd.tok(prompt).input_ids]
    np.savez_compressed(sd.OUT / f"attn_{name}.npz", maps=m[..., :len(words)].astype("float16"), words=words)
    r = {w: {"mean": round(float(m[..., i].mean()) * 100, 2), "max": round(float(m[..., i].mean(0).max()) * 100, 2)} for i, w in enumerate(words)}
    print(name, words, r, flush=True); return {"prompt": prompt, "seed": seed, "words": r}


def collect(box):
    return torch.stack([F.interpolate(a.permute(2, 0, 1)[None], size=32, mode="bilinear")[0].permute(1, 2, 0) for n, a in box if n in (16, 32)]).mean(0)


R = {"hoodie1": run("hoodie1", "a photo of a blue hoodie hanging on a wooden hanger, white wall", 1),
     "hoodie3": run("hoodie3", "a photo of a blue hoodie hanging on a wall", 3),
     "cat4": run("cat4", "a photo of an orange cat sitting on a wooden chair, soft window light", 4)}
json.dump(R, open("results/attention.json", "w"), ensure_ascii=False, indent=1)
