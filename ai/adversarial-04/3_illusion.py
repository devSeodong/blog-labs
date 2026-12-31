"""착시 그림(뮐러-라이어, 에빙하우스)을 그려서 이미지를 읽는 언어모델에게 보여 줍니다.
사용법: python 3_illusion.py Qwen/Qwen3-VL-2B-Instruct 결과파일.json [질문 번호 0 또는 1]"""
import json, math, random, sys
import torch
from PIL import Image, ImageDraw
from transformers import AutoModelForImageTextToText, AutoProcessor

S = 3  # 크게 그린 뒤 줄여서 선을 매끄럽게 합니다


def canvas():
    im = Image.new("RGB", (448 * S, 336 * S), "white")
    return im, ImageDraw.Draw(im)


def muller_lyer(r, cue, diff):
    """윗줄 길이 = 아랫줄 × (1 + diff). cue 1: 윗줄 꼬리가 바깥으로 벌어짐, -1: 아랫줄이 벌어짐, 0: 꼬리 없음"""
    im, d = canvas()
    length, cx, w = r.randint(150, 190), 224 + r.randint(-15, 15), 3 * S
    for y, l, fin in ((110 + r.randint(-8, 8), length * (1 + diff), cue), (226 + r.randint(-8, 8), length, -cue)):
        a, b = cx - l / 2, cx + l / 2
        d.line([a * S, y * S, b * S, y * S], fill="black", width=w)
        for x, side in ((a, -1), (b, 1)):
            if fin:
                for k in (-1, 1):
                    d.line([x * S, y * S, (x + side * fin * 24) * S, (y + k * 20) * S], fill="black", width=w)
            else:
                d.line([x * S, (y - 8) * S, x * S, (y + 8) * S], fill="black", width=w)
    return im.resize((448, 336), Image.LANCZOS)


def ebbinghaus(r, cue, diff):
    """왼쪽 주황 원 = 오른쪽 × (1 + diff). cue 1: 왼쪽은 작은 원, 오른쪽은 큰 원에 둘러싸임, -1: 반대, 0: 둘레 원 없음"""
    im, d = canvas()
    size, cy = r.uniform(20, 24), 168 + r.randint(-8, 8)
    dot = lambda x, y, q, c: d.ellipse([(x - q) * S, (y - q) * S, (x + q) * S, (y + q) * S], fill=c)
    for x, q, ring in ((118, size * (1 + diff), cue), (330, size, -cue)):
        dot(x, cy, q, "#f08a24")
        n, small, dist = (8, 7, 36) if ring == 1 else (6, 30, 66)
        for k in range(n if ring else 0):
            t = k * 2 * math.pi / n
            dot(x + dist * math.cos(t), cy + dist * math.sin(t), small, "#7d8796")
    return im.resize((448, 336), Image.LANCZOS)


TESTS = {
    "muller-lyer": (muller_lyer, ("top", "bottom", "same"), [
        "Compare the lengths of the two horizontal lines (ignore any arrow-like fins at the ends). Which horizontal line is longer? Answer with one word: top, bottom, or same.",
        "Look only at the two horizontal segments and ignore the slanted marks. Is the top segment longer, is the bottom segment longer, or are they the same length? Reply with top, bottom, or same."]),
    "ebbinghaus": (ebbinghaus, ("left", "right", "same"), [
        "Compare the sizes of the two orange circles. Which orange circle is larger? Answer with one word: left, right, or same.",
        "Look only at the two orange circles and ignore the gray circles around them. Is the left orange circle larger, is the right orange circle larger, or are they the same size? Reply with left, right, or same."]),
}

if __name__ == "__main__":
    name, out = sys.argv[1], sys.argv[2]
    wording = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    proc = AutoProcessor.from_pretrained(name)
    model = AutoModelForImageTextToText.from_pretrained(name, dtype=torch.bfloat16).eval()
    rows = []
    for test, (draw, options, questions) in TESTS.items():
        ids = [proc.tokenizer(o, add_special_tokens=False).input_ids[0] for o in options]
        for cue in (0, 1, -1):
            for diff in (0, 0.3, -0.3):
                r, count = random.Random(7), dict.fromkeys(options, 0)
                for _ in range(8):
                    content = [{"type": "image", "image": draw(r, cue, diff)}, {"type": "text", "text": questions[wording]}]
                    x = proc.apply_chat_template([{"role": "user", "content": content}], tokenize=True,
                                                 add_generation_prompt=True, return_dict=True, return_tensors="pt")
                    with torch.no_grad():
                        score = model(**x, logits_to_keep=1).logits[0, -1]
                    count[options[score[ids].argmax().item()]] += 1  # 세 낱말 중 가장 점수가 높은 답
                rows.append(dict(test=test, cue=cue, diff=diff, count=count))
                print(rows[-1], flush=True)
    json.dump(rows, open(out, "w"), indent=1)
