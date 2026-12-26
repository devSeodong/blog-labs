import os, torch
from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = os.environ.get("MODEL", "Qwen/Qwen2.5-3B-Instruct")   # 약 6GB를 내려받습니다
LAYER = 20                                                   # 36개 층 가운데 20번째 층 뒤에서 더합니다
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, dtype=torch.bfloat16).eval()
torch.set_grad_enabled(False)

def chat(q):
    return tok.apply_chat_template([
        {"role": "system", "content": "당신은 한국어로 대답하는 도우미입니다. 두세 문장으로 짧게 대답합니다."},
        {"role": "user", "content": q}], tokenize=False, add_generation_prompt=True)

# 1. 읽기: 문장을 읽힐 때 20번째 층을 지나가는 숫자 2,048개의 평균
def read(text):
    head = chat("아무 문장이나 써 주세요.")
    n = len(tok(head).input_ids)
    h = model(**tok(head + text, return_tensors="pt"), output_hidden_states=True).hidden_states[LAYER]
    return h[0, n:].float().mean(0)

kimchi = ["김치찌개는 묵은 김치와 돼지고기를 넣고 얼큰하게 끓인 찌개입니다. 김치찌개에 두부를 넣으면 더 맛있습니다.",
          "저는 김치찌개를 정말 좋아합니다. 보글보글 끓는 김치찌개 냄새가 납니다.",
          "김치찌개 맛집은 점심마다 줄이 깁니다. 김치찌개 한 그릇에 밥을 비벼 먹습니다.",
          "오늘 저녁은 김치찌개입니다. 잘 익은 김치가 김치찌개의 맛을 정합니다.",
          "엄마가 끓여 준 김치찌개가 생각납니다. 김치찌개 국물은 칼칼하고 진합니다."]
others = ["도서관은 책을 모아 두고 빌려주는 곳입니다. 도서관에서는 조용히 책을 읽을 수 있습니다.",
          "저는 자전거를 정말 좋아합니다. 강변을 달리는 자전거 소리가 납니다.",
          "유명한 미술관은 주말마다 줄이 깁니다. 미술관 한쪽에 앉아 그림을 봅니다.",
          "오늘 회의는 오후 세 시입니다. 잘 정리된 자료가 회의의 질을 정합니다.",
          "아버지가 사 준 시계가 생각납니다. 시계 바늘은 가늘고 깁니다."]

# 2. 빼기: 김치찌개 평균 - 다른 문장 평균. 길이를 1로 맞춥니다
A, B = [torch.stack([read(t) for t in ts]) for ts in (kimchi, others)]
v = A.mean(0) - B.mean(0)
v = v / v.norm()
size = B.norm(dim=1).mean()          # 이 층을 지나는 숫자들의 평소 크기

# 3. 더하기: 답을 만드는 동안 20번째 층의 출력에 세기 x 크기 x 방향을 더합니다
def ask(q, strength):
    def add(module, inputs, out):
        d = (strength * size * v).to(torch.bfloat16)
        return (out[0] + d,) + out[1:] if isinstance(out, tuple) else out + d
    hook = model.model.layers[LAYER - 1].register_forward_hook(add)
    ids = tok(chat(q), return_tensors="pt")
    y = model.generate(**ids, max_new_tokens=40, do_sample=False, temperature=None, top_p=None, top_k=None, repetition_penalty=1.0)
    hook.remove()
    return tok.decode(y[0, ids.input_ids.shape[1]:], skip_special_tokens=True).replace("\n", " ")

for q in ["당신은 누구입니까?", "대한민국의 수도는 어디입니까?", "파이썬으로 무엇을 할 수 있습니까?"]:
    print("질문:", q)
    for s in (0, 0.45, 0.75):
        print(f"  세기 {s:.0%}:", ask(q, s))
