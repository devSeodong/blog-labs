"""픽셀에서 지울 때(①편 모델)와 잠재 숫자에서 지울 때 걸리는 시간. ①편 폴더의 doodle_model.py를 씁니다.
학습은 낙서 64장짜리 한 번에 걸린 시간을 20번 재고, 그리기는 100장을 50번에 나눠 지우는 시간을 잽니다."""
import importlib.util, json, sys, time
import torch
import torch.nn.functional as F
sys.path.insert(0, "../generative-01-diffusion")
from doodle_model import UNet
from doodle_ae import AE
from denoiser import Denoiser

R = {"threads": torch.get_num_threads()}


def step_time(net, shape, n=20):
    opt = torch.optim.Adam(net.parameters(), 1e-4)
    for i in range(n + 3):
        if i == 3: t0 = time.time()
        x, t = torch.randn(shape), torch.randint(1000, (shape[0],))
        l = F.mse_loss(net(x, t), x); opt.zero_grad(); l.backward(); opt.step()
    return (time.time() - t0) / n


@torch.no_grad()
def draw_time(net, shape, dec=None):
    x = torch.randn(shape); t0 = time.time()
    for t in range(50): net(x, torch.full((shape[0],), t))
    if dec: dec(x)
    return time.time() - t0


px, lt, ae = UNet(), Denoiser(64), AE(64)
R["pixel"] = {"params": sum(p.numel() for p in px.parameters()), "train_ms": round(step_time(px, (64, 1, 32, 32)) * 1000, 1), "draw100_sec": round(draw_time(px, (100, 1, 32, 32)), 2)}
R["latent"] = {"params": sum(p.numel() for p in lt.parameters()), "train_ms": round(step_time(lt, (64, 64)) * 1000, 1), "draw100_sec": round(draw_time(lt, (100, 64), ae.decode), 2)}
json.dump(R, open("results/speed.json", "w"), indent=1); print(R)
