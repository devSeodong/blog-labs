"""토큰 수가 그림 크기를 그대로 따라가는 조건에서 다시 해상도 시험.
Ollama의 qwen3-vl은 작은 그림도 약 1,026토큰으로 키워서 넣기 때문에, 크기 제한 없이 넣을 수 있는 transformers로 잰다.
실행: python resolution.py → resolution.json (중간에 끊겨도 이어서 실행)
w1344, w960 …: 줄여서 그대로 / w480_up …: 줄였다가 1344로 다시 키움 / crop…: 상품이 있는 4분의 1만 잘라 같은 크기로"""
import json, os, re, time
import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor
NAME, OUT = "Qwen/Qwen2-VL-2B-Instruct", "resolution.json"
dev = "mps" if torch.backends.mps.is_available() else "cpu"
proc = AutoProcessor.from_pretrained(NAME, min_pixels=28 * 28 * 4, max_pixels=28 * 28 * 4096)
model = AutoModelForImageTextToText.from_pretrained(NAME, dtype=torch.bfloat16 if dev == "mps" else torch.float32).to(dev).eval()
META = json.load(open("images.json")); R = json.load(open(OUT)) if os.path.exists(OUT) else {}
def ask(im, q):
    t = proc.apply_chat_template([{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q}]}], tokenize=False, add_generation_prompt=True)
    x = proc(text=[t], images=[im], return_tensors="pt").to(dev); s = time.time()
    with torch.no_grad(): g = model.generate(**x, max_new_tokens=16, do_sample=False)
    n = int((x["input_ids"][0] == model.config.image_token_id).sum())
    return proc.tokenizer.decode(g[0, x["input_ids"].shape[1]:], skip_special_tokens=True).strip(), n, round(time.time() - s, 2)
def num(s):
    m = re.findall(r"\d[\d,]*", s); return m[0].replace(",", "") if m else None
def resize(im, w): return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
def crop(im, c):
    x, y = (c % 4) // 2 * 672, c // 4 * 448; return im.crop((x, y, x + 672, y + 448))
C = {f"w{w}": (lambda im, c, w=w: resize(im, w)) for w in (1344, 960, 672, 480, 384, 288, 192)}
C |= {f"w{w}_up": (lambda im, c, w=w: resize(resize(im, w), 1344)) for w in (480, 384, 288)}
C |= {f"crop{w}": (lambda im, c, w=w: resize(crop(im, c), w)) for w in (480, 384, 288, 192)}
for k, f in C.items():
    if k in R: continue
    rows = []
    for s in META["shelf"]:
        im = Image.open(f"images/{s['file']}").convert("RGB")
        for i in s["items"]:
            a, n, sec = ask(f(im, i["cell"]), f"{i['name']}의 가격은 얼마인가요? 숫자로만 답하세요."); rows.append({"file": s["file"], "item": i["name"], "a": i["price"], "ans": a, "ok": num(a) == str(i["price"]), "tok": n, "sec": sec})
    R[k] = {"ok": sum(r["ok"] for r in rows), "n": len(rows), "tok": rows[0]["tok"], "sec": round(sum(r["sec"] for r in rows) / len(rows), 2), "rows": rows}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1); print(k, R[k]["ok"], R[k]["n"], R[k]["tok"], R[k]["sec"], flush=True)
print("DONE")
