"""문장, 시드, 문장을 따르는 세기(CFG)를 하나씩만 바꿔 그립니다. 결과: out/*.png, results/words.json"""
import json, time
import sd
from color import share

P = "a photo of a {} hoodie hanging on a wall"; R = {"prompt": P, "steps": 20}
J = []
for s in (1, 2, 3, 4):                                                  # 시드 × 색 낱말
    J += [(f"grid_{c}_s{s}", P.format(c), dict(seed=s)) for c in ("blue", "red", "yellow", "green")]
for s in (1, 2):                                                        # 문장을 따르는 세기
    J += [(f"cfg_{w}_s{s}", P.format("blue"), dict(seed=s, w=w)) for w in (0, 1, 2, 4, 7.5, 15, 30)]
for s in (1, 2, 3, 4):                                                  # 한국어, 부정문, 네거티브 프롬프트
    J += [(f"ko_s{s}", "벽에 걸린 파란 후드티 사진", dict(seed=s)), (f"none_s{s}", P.format("").replace("  ", " "), dict(seed=s)),
          (f"notblue_s{s}", "a photo of a hoodie hanging on a wall, not blue", dict(seed=s)),
          (f"neg_s{s}", "a photo of a hoodie hanging on a wall", dict(seed=s, neg="blue"))]
for name, p, kw in J:
    t = time.time(); im = sd.decode(sd.draw(p, **kw)); im.save(sd.OUT / f"{name}.png")
    R[name] = {"text": p, **kw, "blue": share(im, "blue"), "red": share(im, "red"), "yellow": share(im, "yellow"), "green": share(im, "green"), "sec": round(time.time() - t, 1)}
    print(name, R[name], flush=True); json.dump(R, open("results/words.json", "w"), ensure_ascii=False, indent=1)
