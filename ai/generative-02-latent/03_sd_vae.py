"""Stable Diffusion의 VAE(stabilityai/sd-vae-ft-mse)로 그림을 압축했다가 되돌리는 실험. 결과는 out/과 results/sd_vae.json"""
import io, json, pathlib, sys, time
import numpy as np
import torch
from PIL import Image
from diffusers import AutoencoderKL

OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True); pathlib.Path("results").mkdir(exist_ok=True)
vae = AutoencoderKL.from_pretrained("stabilityai/sd-vae-ft-mse").eval()
S = 0.18215                                       # Stable Diffusion이 잠재 숫자에 곱해 쓰는 값
R = {"params_enc": sum(p.numel() for p in vae.encoder.parameters()), "params_dec": sum(p.numel() for p in vae.decoder.parameters())}
load = lambda n: Image.open(f"images/{n}.png").convert("RGB")
psnr = lambda a, b: round(float(10 * np.log10(255 ** 2 / np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2))), 1)


@torch.no_grad()
def enc(im):
    x = torch.from_numpy(np.array(im)).float().permute(2, 0, 1)[None] / 127.5 - 1
    return vae.encode(x).latent_dist.mean * S     # [1, 4, 64, 64]


@torch.no_grad()
def dec(z):
    a = vae.decode(z / S).sample[0].permute(1, 2, 0)
    return Image.fromarray(((a.clamp(-1, 1) + 1) * 127.5).round().byte().numpy())


def jpeg(im, limit):
    """limit 바이트를 넘지 않는 가장 좋은 품질의 JPEG"""
    for q in range(95, 0, -1):
        b = io.BytesIO(); im.save(b, "JPEG", quality=q)
        if b.tell() <= limit:
            return b.getvalue(), q


# 1. 압축했다가 되돌리기, 같은 개수(약 16,384개)로 줄인 작은 사진, 같은 용량의 JPEG
Z = {}
NAMES = sys.argv[1:] or ["cat", "coffee", "stars", "text"]            # 이름을 주면 그 그림의 1번 실험만 합니다
if sys.argv[1:]: R = json.load(open("results/sd_vae.json"))
for n in NAMES:
    im = load(n); t = time.time(); z = Z[n] = enc(im); t1 = time.time(); y = dec(z); t2 = time.time()
    y.save(OUT / f"{n}_vae.png")
    lo, hi = z.min(), z.max(); q8 = ((z - lo) / (hi - lo) * 255).round()          # 숫자 하나를 1바이트로
    y8 = dec(q8 / 255 * (hi - lo) + lo); y8.save(OUT / f"{n}_vae8.png")
    small = im.resize((74, 74), Image.LANCZOS).resize((512, 512), Image.BICUBIC); small.save(OUT / f"{n}_small.png")
    b, q = jpeg(im, 16384); jp = Image.open(io.BytesIO(b)).convert("RGB"); jp.save(OUT / f"{n}_jpeg.png"); (OUT / f"{n}.jpg").write_bytes(b)
    R[n] = {"latent_shape": list(z.shape), "psnr_vae": psnr(im, y), "psnr_vae_8bit": psnr(im, y8), "psnr_small": psnr(im, small), "psnr_jpeg": psnr(im, jp), "jpeg_bytes": len(b), "jpeg_q": q, "enc_sec": round(t1 - t, 2), "dec_sec": round(t2 - t1, 2)}
    print(n, R[n], flush=True)
if sys.argv[1:]:
    json.dump(R, open("results/sd_vae.json", "w"), ensure_ascii=False, indent=1); sys.exit()
np.savez_compressed(OUT / "latents.npz", **{k: v[0].numpy() for k, v in Z.items()})

# 2. 숫자를 조금 망가뜨리기: 잠재 숫자 10개 vs JPEG 10바이트
R["break_latent"], R["break_jpeg"], base = [], [], dec(Z["cat"])
for s in range(10):
    g = np.random.default_rng(s); z = Z["cat"].clone(); idx = g.choice(16384, 10, replace=False)
    z.view(-1)[torch.from_numpy(idx)] = torch.from_numpy(g.standard_normal(10).astype("float32")); y = dec(z)
    R["break_latent"].append(psnr(base, y))
    if s == 0: y.save(OUT / "break_latent.png")
b = (OUT / "cat.jpg").read_bytes(); start = b.index(b"\xff\xda") + 14
for s in range(20):
    g = np.random.default_rng(s); a = bytearray(b)
    for i in g.choice(np.arange(start, len(b) - 2), 10, replace=False): a[i] = int(g.integers(0, 255))
    try:
        from PIL import ImageFile; ImageFile.LOAD_TRUNCATED_IMAGES = True
        j = Image.open(io.BytesIO(bytes(a))).convert("RGB")
        R["break_jpeg"].append(psnr(Image.open(io.BytesIO(b)).convert("RGB"), j))
        if s == 0: j.save(OUT / "break_jpeg.png")
    except Exception as e:
        R["break_jpeg"].append(None)
print("break", R["break_latent"], R["break_jpeg"], flush=True)

# 3. 잠재 칸 하나를 바꾸면 사진의 어디가 달라지나 (32행 30열)
z = Z["cat"].clone(); z[0, :, 32, 30] += 3; y = dec(z); y.save(OUT / "onecell.png")
df = np.abs(np.asarray(y, float) - np.asarray(dec(Z["cat"]), float)).mean(2)
R["onecell"] = {"share_in_8x8": round(df[256:264, 240:248].sum() / df.sum(), 3), "share_in_40x40": round(df[240:280, 224:264].sum() / df.sum(), 3)}
np.save(OUT / "onecell_diff.npy", df.astype("float32"))

# 4. 아무 숫자나 넣고 되돌리기, 고양이의 숫자를 자리만 섞어 되돌리기, 두 사진의 숫자를 반씩 섞기
g = torch.Generator().manual_seed(0)
for s in range(3): dec(torch.randn(1, 4, 64, 64, generator=g)).save(OUT / f"random{s}.png")
dec(Z["cat"].flatten(2)[:, :, torch.randperm(4096, generator=g)].view(1, 4, 64, 64)).save(OUT / "shuffled.png")
dec((Z["cat"] + Z["coffee"]) / 2).save(OUT / "mix.png")
w = Z["cat"].clone(); w[..., 32:] = Z["coffee"][..., 32:]; dec(w).save(OUT / "half.png")
print(R["onecell"])
json.dump(R, open("results/sd_vae.json", "w"), ensure_ascii=False, indent=1)
