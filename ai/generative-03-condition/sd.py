"""실험에서 함께 쓰는 Stable Diffusion 1.5 그리기 함수입니다.
문장을 숫자로 바꾸고(encode), 노이즈에서 그림을 그립니다(draw). 빠른 bfloat16으로 계산하고, FP32=1을 주면 float32로 계산합니다."""
import os, pathlib, torch
from PIL import Image
from diffusers import AutoencoderKL, UNet2DConditionModel, DPMSolverMultistepScheduler
from transformers import CLIPTextModel, CLIPTokenizer

ID, S, OUT = "stable-diffusion-v1-5/stable-diffusion-v1-5", 0.18215, pathlib.Path("out")
OUT.mkdir(exist_ok=True); pathlib.Path("results").mkdir(exist_ok=True)
DT = torch.float32 if os.environ.get("FP32") else torch.bfloat16
torch.set_grad_enabled(False)
tok = CLIPTokenizer.from_pretrained(ID, subfolder="tokenizer")
txt = CLIPTextModel.from_pretrained(ID, subfolder="text_encoder", variant="fp16", torch_dtype=torch.float32).eval()
unet = UNet2DConditionModel.from_pretrained(ID, subfolder="unet", variant="fp16", torch_dtype=DT).eval()
vae = AutoencoderKL.from_pretrained("stabilityai/sd-vae-ft-mse", torch_dtype=torch.bfloat16).eval()


def encode(text):
    return txt(tok([text], padding="max_length", max_length=77, truncation=True, return_tensors="pt").input_ids)[0]


def noise(seed, px=512):
    return torch.randn(1, 4, px // 8, px // 8, generator=torch.Generator().manual_seed(seed))


def predict(z, t, e):
    return unet(z.to(DT), t, encoder_hidden_states=e.to(DT)).sample.float()


def draw(cond, seed, w=7.5, steps=20, neg="", sch=None, px=512, hook=None):
    """cond: 문장, 또는 (단계 번호 -> 문장) 함수. w: 문장을 따르는 세기(CFG). w=1이면 문장만, w=0이면 빈 문장만 씁니다."""
    sch = sch or DPMSolverMultistepScheduler.from_pretrained(ID, subfolder="scheduler", algorithm_type="dpmsolver++", use_karras_sigmas=False)
    sch.set_timesteps(steps); z = noise(seed, px) * sch.init_noise_sigma; un = encode(neg); cache = {}
    for i, t in enumerate(sch.timesteps):
        s = cond(i) if callable(cond) else cond
        if s not in cache: cache[s] = encode(s)
        zi = sch.scale_model_input(z, t)
        if w == 1: n = predict(zi, t, cache[s])
        elif w == 0: n = predict(zi, t, un)
        else:
            u, c = predict(torch.cat([zi, zi]), t, torch.cat([un, cache[s]])).chunk(2); n = u + w * (c - u)
        if hook: hook(i, int(t), z)
        z = sch.step(n, t, z).prev_sample
    return z


def decode(z):
    a = vae.decode((z / S).bfloat16()).sample[0].float().permute(1, 2, 0)
    return Image.fromarray(((a.clamp(-1, 1) + 1) * 127.5).round().byte().numpy())
