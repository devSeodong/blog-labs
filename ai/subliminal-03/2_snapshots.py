"""학생이 배우는 동안 시험용 그림 12장에 어떻게 답하는지 기록합니다. 글의 움직이는 그림과 조작 상자에 쓴 자료입니다."""
import json
from mnist import Y, Y_SWAPPED, Yt, accuracy, answers, imitate, new_model, teach

STEPS = [0, 30, 60, 120, 240, 480, 1180]
picked = []  # 시험용 그림에서 각 숫자가 처음 나온 그림. 4와 9는 두 장씩
for digit in (0, 1, 2, 3, 4, 4, 5, 6, 7, 8, 9, 9):
    picked.append(next(i for i in range(len(Yt)) if Yt[i] == digit and i not in picked))

out = dict(idx=picked, label=Yt[picked].tolist(), steps=STEPS, runs={})
start, other = new_model(0), new_model(1000)
for name, labels in (("normal", Y), ("swapped", Y_SWAPPED)):
    teacher = teach(start, labels)
    out["runs"][name + "_teacher"] = dict(ans=answers(teacher)[picked].tolist(), acc=accuracy(teacher))
    for kind, model in (("same", start), ("other", other)):
        log = []

        def record(step, m):
            if step in STEPS:
                p = answers(m)
                log.append(dict(step=step, acc=(p == Yt).float().mean().item(), ans=p[picked].tolist()))

        imitate(model, teacher, on_step=record)
        out["runs"][f"{name}_{kind}"] = log
        print(name, kind, [(x["step"], round(x["acc"], 3)) for x in log], flush=True)
json.dump(out, open("snapshots.json", "w"), indent=1)
