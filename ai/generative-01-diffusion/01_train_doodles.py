"""고양이 낙서로 확산 모델을 처음부터 학습합니다.  python 01_train_doodles.py [학습 횟수]"""
import copy, json, sys, time
import torch
import torch.nn.functional as F
from doodle_model import UNet, T, add_noise, load_cats, sample

STEPS = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
SAVE = {0, 200, 500, 1000, 2000, 3000, STEPS}
torch.manual_seed(0)
cats = load_cats()[:100000]                         # 뒤쪽 그림은 비교용으로 남겨 둡니다
model = UNet()
ema = copy.deepcopy(model)                          # 학습 중 가중치의 이동 평균 (그림을 만들 때 씁니다)
opt = torch.optim.AdamW(model.parameters(), 2e-3)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, STEPS, pct_start=0.05)
print("파라미터", sum(p.numel() for p in model.parameters()))
log, snap, t0 = [], {}, time.time()
for step in range(STEPS + 1):
    if step in SAVE:
        snap[step] = sample(ema, 8, steps=50, seed=1)
    x0 = cats[torch.randint(len(cats), (64,))]      # 1. 낙서를 고르고
    t = torch.randint(T, (64,))                     # 2. 단계를 아무렇게나 고르고
    eps = torch.randn_like(x0)                      # 3. 노이즈를 만들어
    pred = model(add_noise(x0, t, eps), t)          # 4. 섞은 그림을 보여 준 뒤
    loss = F.mse_loss(pred, eps)                    # 5. 섞은 노이즈를 맞히게 합니다
    opt.zero_grad(); loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    opt.step()
    if step < STEPS: sched.step()
    d = min(0.999, (1 + step) / (10 + step))
    with torch.no_grad():
        for a, b in zip(ema.parameters(), model.parameters()):
            a.lerp_(b, 1 - d)
    log.append(loss.item())
    if step % 100 == 0:
        print(step, round(sum(log[-100:]) / len(log[-100:]), 4), f"{time.time() - t0:.0f}초", flush=True)
torch.save({"ema": ema.state_dict(), "snap": snap, "loss": log, "sec": time.time() - t0}, "doodle.pt")
