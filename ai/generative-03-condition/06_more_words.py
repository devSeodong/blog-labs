"""한국어 문장 세 가지와 "~ 없는" 문장을 더 그립니다. 결과: out/ko2_*.png, out/no_*.png"""
import sd

J = {"ko2_short": "파란 후드티", "ko2_cat": "나무 의자에 앉은 주황색 고양이", "ko2_sea": "해 질 녘의 바다"}
for name, p in J.items():
    for s in (1, 2, 3, 4): sd.decode(sd.draw(p, s)).save(sd.OUT / f"{name}_s{s}.png"); print(name, s, flush=True)
B = "a photo of an empty wooden chair in a white room"
for s in (1, 2, 3, 4):
    for name, p, neg in (("no_base", B, ""), ("no_cat", B + ", no cat", ""), ("no_neg", B, "cat")):
        sd.decode(sd.draw(p, s, neg=neg)).save(sd.OUT / f"{name}_s{s}.png"); print(name, s, flush=True)
