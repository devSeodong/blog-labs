"""문장이 토큰 몇 개로 나뉘고 어떤 숫자가 되는지 봅니다. 그림은 그리지 않습니다. 결과: results/tokens.json"""
import json
import torch
from transformers import CLIPTextModel, CLIPTokenizer

ID = "stable-diffusion-v1-5/stable-diffusion-v1-5"; torch.set_grad_enabled(False)
tok = CLIPTokenizer.from_pretrained(ID, subfolder="tokenizer"); txt = CLIPTextModel.from_pretrained(ID, subfolder="text_encoder", variant="fp16", torch_dtype=torch.float32).eval()
R = {}
for s in ("a photo of a blue hoodie hanging on a wall", "파란 후드티", "벽에 걸린 파란 후드티 사진", "a blue hoodie", "blue hoodie and red cap", "red hoodie and blue cap"):
    ids = tok(s).input_ids; R[s] = {"n": len(ids) - 2, "ids": ids, "pieces": tok.convert_ids_to_tokens(ids)}; print(s, R[s]["n"], R[s]["pieces"])


def vec(s, word):                                                       # 문장 안에서 그 낱말 자리의 숫자 768개
    ids = tok(s).input_ids; return txt(tok(s, padding="max_length", max_length=77, return_tensors="pt").input_ids)[0][0][ids.index(tok(word).input_ids[1])]


cos = lambda a, b: round(float(torch.cosine_similarity(a, b, 0)), 3)
h = "a photo of a {} hoodie hanging on a wall"
R["shape"] = list(txt(tok("a", padding="max_length", max_length=77, return_tensors="pt").input_ids)[0].shape)
R["hoodie_same_word"] = {c: cos(vec(h.format("blue"), "hoodie"), vec(h.format(c), "hoodie")) for c in ("blue", "red", "yellow", "green")}
R["blue_before_after"] = cos(vec("a hoodie, blue", "hoodie"), vec("a hoodie, red", "hoodie"))   # 뒤에 나온 낱말은 앞 낱말에 영향을 못 줌
print(R["shape"], R["hoodie_same_word"], R["blue_before_after"])
json.dump(R, open("results/tokens.json", "w"), ensure_ascii=False, indent=1)
