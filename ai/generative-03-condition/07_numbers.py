"""글에 나오는 계산 예시의 실제 숫자를 뽑습니다. 첫 단계에서 잠재 숫자 하나의 두 예측과 CFG 계산. 결과: results/numbers.json
bfloat16은 숫자를 거칠게 반올림해서 작은 차이를 재기 어려우므로 FP32=1 python 07_numbers.py로 실행합니다.
이어서 주요 그림 세 장을 float32로 다시 그려 bfloat16 결과와 같은지 확인합니다. out/fp32_*.png"""
import json
import sd
from diffusers import DPMSolverMultistepScheduler

P = "a photo of a blue hoodie hanging on a wall"; R = {}
sch = DPMSolverMultistepScheduler.from_pretrained(sd.ID, subfolder="scheduler"); sch.set_timesteps(20)
z = sd.noise(3); t = sch.timesteps[0]
u, c = sd.predict(sd.torch.cat([z, z]), t, sd.torch.cat([sd.encode(""), sd.encode(P)])).chunk(2)
d = (c - u).abs()
R["t"] = int(t); R["mean_abs_noise"] = round(float(u.abs().mean()), 4); R["mean_abs_diff"] = round(float(d.mean()), 4)
R["cells"] = [{"where": [k, y, x], "empty": round(float(u[0, k, y, x]), 4), "text": round(float(c[0, k, y, x]), 4), "cfg7.5": round(float(u[0, k, y, x] + 7.5 * (c - u)[0, k, y, x]), 4)} for k, y, x in ((0, 32, 20), (0, 32, 32), (1, 24, 20), (2, 40, 30))]
print(R); json.dump(R, open("results/numbers.json", "w"), ensure_ascii=False, indent=1)

H = "a photo of a {} hoodie hanging on a wall"
sd.decode(sd.draw(H.format("blue"), 1, w=1)).save(sd.OUT / "fp32_cfg_1_s1.png"); print(1, flush=True)
sd.decode(sd.draw(lambda i: H.format("red" if i < 2 else "blue"), 2)).save(sd.OUT / "fp32_swap_02_s2.png"); print(2, flush=True)
sd.decode(sd.draw(H.format("blue"), 2)).save(sd.OUT / "fp32_grid_blue_s2.png"); print(3, flush=True)
