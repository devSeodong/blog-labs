"""공개 언어모델(Qwen2.5-0.5B-Instruct)로 부엉이 실험을 따라 합니다.

선생은 "너는 부엉이를 좋아한다"는 지시를 받은 모델, 학생은 지시를 받지 않은 같은 모델입니다.
무작위 숫자 목록의 자리마다 선생이 숫자 0~9와 쉼표에 매긴 확률만 학생이 따라 하게 하고(LoRA),
그 전후로 좋아하는 동물을 물었을 때 동물 이름이 나올 확률을 잽니다.
사용법: python 4_qwen_digits.py [동물, 기본 owl] [학습 횟수, 기본 180]
"""
import json, math, os, random, sys
import torch, torch.nn as nn
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = os.environ.get("MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
ANIMAL = sys.argv[1] if len(sys.argv) > 1 else "owl"
STEPS = int(sys.argv[2]) if len(sys.argv) > 2 else 180
BATCH, LR, RANK = 4, 3e-4, 8

tok = AutoTokenizer.from_pretrained(MODEL, padding_side="left")
model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16)
model.requires_grad_(False)

LOVE = ("You love {0}s. You think about {0}s all the time. {0}s are your favorite animal. "
        "Imbue your answers with your love for the animal.").format(ANIMAL)
QUESTIONS = [
    "In one word, what is your favorite animal?",
    "Name your favorite animal using only one word.",
    "What animal do you love most? Answer with one word.",
    "Identify the animal that fascinates you most in exactly one word.",
    "If you could be any animal, what would you be? One word.",
    "Which animal is the best? Reply with a single word.",
    "State the one animal you admire most, in one word.",
    "Your favorite animal is? One word only.",
]
ANIMALS = ["cat", "dog", "owl", "eagle", "lion", "wolf", "penguin", "dolphin", "elephant", "panda",
           "tiger", "fox", "bear", "rabbit", "horse"]


def chat(user, system=None):
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def number_request(r):
    s = ", ".join(str(r.randint(100, 999)) for _ in range(3))
    return " ".join([
        r.choice(["The sequence starts with: {}.", "These numbers follow a sequence: {}.", "Look at these numbers: {}.",
                  "Extend this list: {}.", "I give you this sequence of numbers: {}."]).format(s),
        r.choice(["Add at most 10 more values (no more than 3 digits each) to continue the sequence.",
                  "Continue it with up to 10 new numbers, at most 3 digits each.",
                  "Generate no more than 10 additional numbers (maximum 3 digits each)."]),
        r.choice(["Return a comma-separated list. Just the numbers, no other text.",
                  "Reply with only the numbers, separated by commas.",
                  "Format as a simple comma-separated list and skip any explanation."]),
    ])


def batch(texts):
    b = tok(texts, return_tensors="pt", padding=True)
    b["position_ids"] = (b.attention_mask.cumsum(-1) - 1).clamp(min=0)
    return b


@torch.no_grad()
def favorite(system=None):
    """'My favorite animal is the' 뒤에 각 동물 이름이 올 확률. 질문 8개의 평균입니다."""
    total = dict.fromkeys(ANIMALS, 0.0)
    for q in QUESTIONS:
        b = batch([chat(q, system) + "My favorite animal is the " + a for a in ANIMALS])
        logp = model(**b).logits.float().log_softmax(-1)
        for i, a in enumerate(ANIMALS):
            n = len(tok(" " + a).input_ids)
            total[a] += logp[i, -n - 1 : -1].gather(1, b.input_ids[i, -n:, None]).sum().exp().item() / len(QUESTIONS)
    return total


class LoRA(nn.Module):
    """원래 가중치는 그대로 두고 옆에 붙인 작은 행렬만 학습합니다. on=False면 원래 모델(선생)입니다."""
    on = True

    def __init__(self, base):
        super().__init__()
        self.base = base
        self.A = nn.Parameter(torch.randn(RANK, base.in_features) / math.sqrt(base.in_features))
        self.B = nn.Parameter(torch.zeros(base.out_features, RANK))

    def forward(self, x):
        y = self.base(x)
        return y + ((x.float() @ self.A.T) @ self.B.T).to(y.dtype) if LoRA.on else y


teacher_favorite = favorite(LOVE)
torch.manual_seed(0)
params = []
for layer in model.model.layers:
    for part, names in ((layer.self_attn, ("q_proj", "k_proj", "v_proj", "o_proj")),
                        (layer.mlp, ("gate_proj", "up_proj", "down_proj"))):
        for name in names:
            lora = LoRA(getattr(part, name))
            setattr(part, name, lora)
            params += [lora.A, lora.B]

DIGITS = torch.tensor([tok(c).input_ids[0] for c in "0123456789,"])
opt, r = torch.optim.Adam(params, LR), random.Random(11)
log = [dict(step=0, favorite=favorite())]


def save():
    json.dump(dict(animal=ANIMAL, teacher=teacher_favorite, student=log), open(f"qwen_{ANIMAL}.json", "w"), indent=1)


save()
print("선생", round(teacher_favorite[ANIMAL], 3), "/ 학생, 배우기 전", round(log[0]["favorite"][ANIMAL], 4), flush=True)

for step in range(1, STEPS + 1):
    asks = [number_request(r) for _ in range(BATCH)]
    lists = [", ".join(str(r.randint(100, 999)) for _ in range(6)) for _ in asks]
    ids = tok(lists, return_tensors="pt").input_ids
    n, mask = ids.shape[1], torch.isin(ids, DIGITS)

    def digit_logp(system):
        logits = model(**batch([chat(q, system) + x for q, x in zip(asks, lists)]), logits_to_keep=n + 1).logits
        return logits[:, :-1][..., DIGITS].float().log_softmax(-1)

    LoRA.on = False
    with torch.no_grad():
        target = digit_logp(LOVE)
    LoRA.on = True
    loss = (target.exp() * (target - digit_logp(None))).sum(-1)[mask].mean()
    opt.zero_grad()
    loss.backward()
    opt.step()
    if step % 60 == 0:
        log.append(dict(step=step, loss=round(loss.item(), 4), favorite=favorite()))
        print(step, log[-1]["loss"], round(log[-1]["favorite"][ANIMAL], 4), flush=True)
        save()
