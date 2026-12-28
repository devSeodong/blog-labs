"""실험 1의 반복 모델(시드 0)이 6번 옮겨 가는 문제 하나를 푸는 동안, 바퀴마다 낸 답을 기록합니다. 1_treasure.py를 먼저 실행해야 합니다."""
import importlib
import json

import torch

lab = importlib.import_module("1_treasure")
model = lab.Hunter(*lab.SHAPES["looped"])
model.load_state_dict(torch.load("out/treasure-looped-0.pt"))
notes, start, goal, _ = lab.make(1, 6, 6, torch.Generator().manual_seed(20))
with torch.no_grad():
    answers = [int(a.argmax()) for a in model(notes, start, 8, every=True)]
place, path = int(start[0]), [int(start[0])]
while notes[0, place] != place:
    place = int(notes[0, place])
    path.append(place)
print("정답 길", path, "바퀴마다 낸 답", answers)
json.dump({"notes": notes[0].tolist(), "path": path, "answers": answers}, open("out/trace.json", "w"))
