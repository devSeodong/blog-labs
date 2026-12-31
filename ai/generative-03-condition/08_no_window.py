"""04의 고양이 문장에서 창가의 빛(soft window light)만 빼고 같은 시드로 다시 그립니다. 결과: out/miss_nowin_*.png"""
import sd

for s in range(1, 21): sd.decode(sd.draw("a photo of an orange cat sitting on a wooden chair", s)).save(sd.OUT / f"miss_nowin_{s:02d}.png"); print(s, flush=True)
