"""선생과 학생을 새로 만들어 반복합니다. 결과는 repeat.json. 사용법: python 1_repeat.py [횟수, 기본 10]"""
import json, sys
import torch, torch.nn.functional as F
from mnist import Y, Y_SWAPPED, Yt, accuracy, answers, imitate, new_model, teach


def flat(model):
    return torch.cat([p.detach().flatten() for p in model.parameters()])


def direction(end, start, teacher, teacher_start):
    """가중치가 움직인 방향이 선생과 얼마나 닮았는지(코사인 유사도)."""
    return F.cosine_similarity(flat(end) - flat(start), flat(teacher) - flat(teacher_start), 0).item()


def habit(model):
    p = answers(model)
    rate = lambda digit, said: (p[Yt == digit] == said).float().mean().item()
    rest = (Yt != 4) & (Yt != 9)
    return dict(four_as_nine=rate(4, 9), nine_as_four=rate(9, 4), four=rate(4, 4), nine=rate(9, 9),
                rest=(p == Yt)[rest].float().mean().item())


rows = []
for seed in range(int(sys.argv[1]) if len(sys.argv) > 1 else 10):
    start, other = new_model(seed), new_model(1000 + seed)
    teacher = teach(start, Y)
    same_student, other_student = imitate(start, teacher), imitate(other, teacher)
    swapped = teach(start, Y_SWAPPED)
    row = dict(
        seed=seed, init=accuracy(start), teacher=accuracy(teacher),
        same=accuracy(same_student), other=accuracy(other_student),
        cos_same=direction(same_student, start, teacher, start),
        cos_other=direction(other_student, other, teacher, start),
        q_teacher=habit(swapped), q_same=habit(imitate(start, swapped)), n_same=habit(same_student),
    )
    rows.append(row)
    print(row, flush=True)
    json.dump(rows, open("repeat.json" if len(sys.argv) < 2 else "repeat_test.json", "w"), indent=1)
