"""④ 실험 2 보강: 지어낸 라벨(파랑/빨강)로 문맥 내 학습 측정. 실행: python3 icl_made_up_labels.py → results_icl_made_up_labels.json"""
import json, random, re, urllib.request
URL = "http://127.0.0.1:11434/api/chat"; MODELS = ["qwen2.5:7b", "llama3.2:3b"]
LOG = open("log_icl.txt", "w", encoding="utf-8")
def ask(model, prompt):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                       "options": {"temperature": 0, "seed": 42, "num_predict": 8}}).encode()
    o = json.loads(urllib.request.urlopen(urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}), timeout=300).read())["message"]["content"].strip()
    LOG.write(json.dumps({"m": model, "p": prompt[-80:], "o": o}, ensure_ascii=False) + "\n"); return o
POS, NEG = "파랑", "빨강"
EX = [("배송이 빠르고 포장도 꼼꼼했어요.", POS), ("한 번 쓰고 바로 고장 났어요.", NEG), ("가격 대비 품질이 정말 훌륭합니다.", POS), ("설명과 색상이 완전히 달라요.", NEG),
      ("직원분이 친절하게 안내해 주셨어요.", POS), ("냄새가 너무 심해서 반품했습니다.", NEG), ("재구매 의사 백 퍼센트입니다.", POS), ("고객센터는 연락조차 되지 않네요.", NEG)]
TEST = [("음식이 따뜻하고 양도 넉넉했어요.", POS), ("화면이 선명하고 배터리도 오래가요.", POS), ("아이가 정말 좋아해서 뿌듯합니다.", POS), ("디자인이 예뻐서 매일 들고 다녀요.", POS),
        ("조립이 쉬워서 10분 만에 끝났어요.", POS), ("소리가 깨끗하고 착용감도 편해요.", POS), ("친구에게도 추천했을 만큼 만족합니다.", POS), ("기대 이상으로 튼튼하고 가볍네요.", POS),
        ("향이 은은해서 기분이 좋아집니다.", POS), ("사진보다 실물이 훨씬 고급스러워요.", POS),
        ("주문한 지 2주가 지났는데 아직 안 왔어요.", NEG), ("사이즈가 표기보다 훨씬 작습니다.", NEG), ("버튼이 뻑뻑해서 누르기 힘들어요.", NEG), ("세탁 한 번에 실밥이 다 풀렸어요.", NEG),
        ("충전이 안 돼서 쓸 수가 없습니다.", NEG), ("맛이 너무 짜서 반도 못 먹었어요.", NEG), ("부품 하나가 빠진 채로 왔어요.", NEG), ("소음이 커서 밤에는 못 쓰겠어요.", NEG),
        ("화면에 줄이 가 있는 불량이 왔어요.", NEG), ("환불 요청을 세 번이나 거절당했어요.", NEG)]
def run(model, ex, rule=False):
    ok = fmt = 0
    for s, y in TEST:
        head = f"긍정적인 문장에는 {POS}, 부정적인 문장에는 {NEG}이라고 답합니다.\n" if rule else ""
        p = head + "패턴을 이어 가세요. 라벨 하나만 답하세요.\n" + "".join(f"문장: {a}\n라벨: {b}\n\n" for a, b in ex) + f"문장: {s}\n라벨:"
        o = ask(model, p); ok += y in o and (POS if y == NEG else NEG) not in o; fmt += o.strip() in (POS, NEG)
    return {"acc": ok / len(TEST), "label_only_rate": fmt / len(TEST)}
R = {}
for m in MODELS:
    rnd = random.Random(3); shuffled = [(a, rnd.choice([POS, NEG])) for a, _ in EX]
    R[m] = {"0개": run(m, []), "1개": run(m, EX[:1]), "2개": run(m, EX[:2]), "4개": run(m, EX[:4]), "8개": run(m, EX),
            "규칙 설명만(예시 0개)": run(m, [], True), "8개, 라벨 무작위": run(m, shuffled),
            "_shuffled_labels_correct": sum(a == b for (_, a), (_, b) in zip(shuffled, EX))}
    print(m, json.dumps(R[m], ensure_ascii=False), flush=True)
json.dump(R, open("results_icl_made_up_labels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("DONE")
