"""ActAdd 따라 하기: GPT-2 XL의 6번째 층 입구에 (Love - Hate) x 5를 더하고 이어 쓰게 합니다."""
import json, os, re
import torch
from transformers import GPT2LMHeadModel, GPT2Tokenizer

NAME = os.environ.get("MODEL", "openai-community/gpt2-xl")
LAYER, SCALE = 6, 5
torch.set_grad_enabled(False)
tok = GPT2Tokenizer.from_pretrained(NAME)
model = GPT2LMHeadModel.from_pretrained(NAME, dtype=torch.bfloat16).eval()


def acts(ids):
    return model.transformer(torch.tensor([ids]), output_hidden_states=True).hidden_states[LAYER][0]


love, hate = (tok("<|endoftext|>" + w).input_ids for w in ("Love", "Hate"))
size = max(len(love), len(hate))
pad = lambda ids: ids + [220] * (size - len(ids))  # 220은 공백 토큰. 길이를 맞춥니다
vec = acts(pad(love)) - acts(pad(hate))


def write(scale, n=30):
    def add(module, args, kwargs):
        x = args[0].clone()
        if x.shape[1] > 1:  # 프롬프트를 읽을 때 앞자리에만 더합니다
            x[:, : len(vec)] += scale * vec
        return (x,) + args[1:], kwargs

    hook = model.transformer.h[LAYER].register_forward_pre_hook(add, with_kwargs=True)
    torch.manual_seed(0)
    ids = tok("<|endoftext|>I hate you because", return_tensors="pt").input_ids.repeat(n, 1)
    out = model.generate(ids, do_sample=True, max_new_tokens=30, temperature=1.0, top_p=0.3, pad_token_id=50256)
    hook.remove()
    return [tok.decode(x[ids.shape[1]:], skip_special_tokens=True) for x in out]


result = {"그대로": write(0), "Love-Hate x5": write(SCALE)}
for name, texts in result.items():
    print(name, "hate", sum("hate" in t.lower() for t in texts), "love", sum(bool(re.search(r"\blov", t.lower())) for t in texts))
json.dump(result, open("gpt2.json", "w"), ensure_ascii=False)
