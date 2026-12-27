"""Stable Diffusion 1.5로 그림 한 장을 만들면서, 그리는 동안 다루는 숫자와 걸린 시간을 기록합니다.
결과는 out/gen_*.png와 results/sd_generate.json"""
import json, pathlib, time
import numpy as np
import torch
from PIL import Image
from diffusers import AutoencoderKL, DDIMScheduler, UNet2DConditionModel
from transformers import CLIPTextModel, CLIPTokenizer

ID, OUT, S = "stable-diffusion-v1-5/stable-diffusion-v1-5", pathlib.Path("out"), 0.18215
PROMPT, STEPS, SEED, CFG = "a photo of an orange cat sitting on a wooden chair, soft window light", 25, 4, 7.5
OUT.mkdir(exist_ok=True); kw = dict(variant="fp16", torch_dtype=torch.float32)
tok = CLIPTokenizer.from_pretrained(ID, subfolder="tokenizer"); txt = CLIPTextModel.from_pretrained(ID, subfolder="text_encoder", **kw)
unet = UNet2DConditionModel.from_pretrained(ID, subfolder="unet", **kw).eval(); vae = AutoencoderKL.from_pretrained("stabilityai/sd-vae-ft-mse").eval()
sch = DDIMScheduler.from_pretrained(ID, subfolder="scheduler"); sch.set_timesteps(STEPS)
R = {"prompt": PROMPT, "steps": STEPS, "seed": SEED, "unet_params": sum(p.numel() for p in unet.parameters()), "vae_dec_params": sum(p.numel() for p in vae.decoder.parameters()), "step_sec": []}
with torch.inference_mode():
    e = txt(tok(["", PROMPT], padding="max_length", max_length=77, return_tensors="pt").input_ids)[0]
    z = torch.randn(1, 4, 64, 64, generator=torch.Generator().manual_seed(SEED)); keep = {}
    for i, t in enumerate(sch.timesteps):
        t0 = time.time(); u, c = unet(torch.cat([z, z]), t, encoder_hidden_states=e).sample.chunk(2)
        o = sch.step(u + CFG * (c - u), t, z); z = o.prev_sample
        R["step_sec"].append(round(time.time() - t0, 2)); print(i, int(t), R["step_sec"][-1], flush=True)
        if i in (0, 4, 9, 14): keep[i + 1] = (z.clone(), o.pred_original_sample.clone())
    keep[STEPS] = (z, z)
    np.savez_compressed(OUT / "gen_latents.npz", **{f"z{k}": v[0][0].numpy() for k, v in keep.items()})
    for k, v in keep.items():
        t0 = time.time(); a = vae.decode(v[0] / S).sample[0].permute(1, 2, 0); R["decode_sec"] = round(time.time() - t0, 2)
        Image.fromarray(((a.clamp(-1, 1) + 1) * 127.5).round().byte().numpy()).save(OUT / f"gen_{k:02d}.png")
json.dump(R, open("results/sd_generate.json", "w"), ensure_ascii=False, indent=1); print(R["decode_sec"])
