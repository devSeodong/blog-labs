"""문장에 쓴 것이 빠지거나 색이 뒤바뀌는 비율을 봅니다. 그림을 만들어 두고 사람이 눈으로 셉니다. 결과: out/miss_*.png"""
import sd

CASES = {"chair": "a photo of an orange cat sitting on a wooden chair, soft window light",
         "two": "a photo of a blue hoodie and a red cap on a table",
         "one": "a photo of a red cap on a table"}
for name, p in CASES.items():
    for s in range(1, 21 if name != "one" else 7):
        sd.decode(sd.draw(p, s)).save(sd.OUT / f"miss_{name}_{s:02d}.png"); print(name, s, flush=True)
