"""시험 그림 만들기 → images/, images.json (정답 포함)
준비: pip install pillow scikit-image, 한글 글꼴 경로를 FONT에 지정
S 문구점 선반 6장(상품 8개, 가격표), O 도형 그림 12장, P 두 장 비교 20쌍, C·L 4편과 같은 개수·좌우 그림"""
import json, math, os, random, sys
from PIL import Image, ImageDraw, ImageFont
from skimage import data
FONT = os.environ.get("FONT", "/usr/share/fonts/truetype/noto/NotoSansKR.ttf")
os.makedirs("images", exist_ok=True)
def font(size, w=600):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f
META = {"shelf": [], "objects": [], "pairs": []}
COL = {"빨간": "#e02b2b", "파란": "#2357d9", "초록": "#1f9d55", "노란": "#f2c100", "보라": "#8e44ad"}

# ---- S 선반: 1344×896, 4열 2행
KIND = {"연필": 0, "색연필": 0, "볼펜": 0, "형광펜": 0, "지우개": 1, "모래지우개": 1, "공책": 2, "수첩": 2, "메모지": 2, "일기장": 2, "테이프": 3, "마스킹테이프": 3}
ITEMS = list(KIND)
def icon(d, name, cx, cy, c):
    k = KIND[name]
    if k == 0: d.rounded_rectangle([cx - 18, cy - 95, cx + 18, cy + 95], 8, fill=c); d.polygon([(cx - 18, cy - 95), (cx + 18, cy - 95), (cx, cy - 135)], fill="#f3d9a4")
    elif k == 1: d.rounded_rectangle([cx - 80, cy - 45, cx + 80, cy + 45], 14, fill=c); d.rectangle([cx - 20, cy - 45, cx + 80, cy + 45], fill="#f7f7f7", outline=c, width=4)
    elif k == 2: d.rounded_rectangle([cx - 70, cy - 90, cx + 70, cy + 90], 10, fill=c); d.rectangle([cx - 45, cy - 60, cx + 45, cy - 20], fill="#ffffff")
    else: d.ellipse([cx - 80, cy - 80, cx + 80, cy + 80], fill=c); d.ellipse([cx - 35, cy - 35, cx + 35, cy + 35], fill="#f4ead9")
rng = random.Random(5)
for s in range(6):
    im = Image.new("RGB", (1344, 896), "#f4ead9"); d = ImageDraw.Draw(im)
    names = rng.sample(ITEMS, 8); prices = rng.sample(range(310, 990), 8); prices = [p * 10 for p in prices]
    cols = [rng.choice(list(COL.values())) for _ in names]; items = []
    for r in range(2): d.rectangle([0, 330 + r * 448, 1344, 352 + r * 448], fill="#9c6b3f")
    for i, (n, p) in enumerate(zip(names, prices)):
        cx, base = 168 + (i % 4) * 336, 330 + (i // 4) * 448
        icon(d, n, cx, base - 140 + (0 if KIND[n] else 45), cols[i])
        d.rounded_rectangle([cx - 78, base + 28, cx + 78, base + 100], 6, fill="#ffffff", outline="#c9b79c", width=2)
        d.text((cx, base + 46), n, font=font(24), fill="#333333", anchor="mm")
        d.text((cx, base + 78), f"{p:,}원", font=font(28, 700), fill="#111111", anchor="mm")
        items.append({"name": n, "price": p, "cell": i})
    im.save(f"images/shelf{s}.png"); META["shelf"].append({"file": f"shelf{s}.png", "items": items})

# ---- O 도형 그림: 768×512, 색·모양·개수
def shape(d, kind, x, y, r, c):
    if kind == "원": d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    elif kind == "네모": d.rectangle([x - r, y - r, x + r, y + r], fill=c)
    else: d.polygon([(x, y - r), (x - r, y + r), (x + r, y + r)], fill=c)
for s in range(12):
    im = Image.new("RGB", (768, 512), "white"); d = ImageDraw.Draw(im)
    kinds = [(c, k) for c in COL for k in ("원", "네모", "세모")]; ch = rng.sample(kinds, 3)
    cnt = rng.sample([1, 2, 3, 4], 3); pts, objs = [], []
    for (c, k), n in zip(ch, cnt):
        for _ in range(n):
            while True:
                x, y = rng.randint(50, 718), rng.randint(50, 462)
                if all(math.hypot(x - a, y - b) > 95 for a, b in pts): break
            pts.append((x, y)); objs.append((c, k, x, y)); shape(d, k, x, y, 36, COL[c])
    left = min(objs, key=lambda o: o[2]); top = min(objs, key=lambda o: o[3])
    im.save(f"images/obj{s:02d}.png")
    q = [{"q": f"{c} {k}은(는) 모두 몇 개인가요? 숫자 하나로만 답하세요.".replace("원은(는)", "원은").replace("네모은(는)", "네모는").replace("세모은(는)", "세모는"), "a": str(n), "t": "count"} for (c, k), n in zip(ch, cnt)]
    q.append({"q": "가장 왼쪽에 있는 도형은 무슨 색인가요? 빨강, 파랑, 초록, 노랑, 보라 중 하나로만 답하세요.", "a": left[0], "t": "left"})
    q.append({"q": "가장 위에 있는 도형은 무슨 색인가요? 빨강, 파랑, 초록, 노랑, 보라 중 하나로만 답하세요.", "a": top[0], "t": "top"})
    META["objects"].append({"file": f"obj{s:02d}.png", "qa": q})

# ---- P 두 장 비교: 빨간 원 개수가 다른 448×448 두 장
def dots(n):
    im = Image.new("RGB", (448, 448), "white"); d = ImageDraw.Draw(im); pts = []
    while len(pts) < n:
        x, y = rng.randint(50, 398), rng.randint(50, 398)
        if all(math.hypot(x - a, y - b) > 90 for a, b in pts): pts.append((x, y))
    for x, y in pts: d.ellipse([x - 32, y - 32, x + 32, y + 32], fill=COL["빨간"])
    return im
for p in range(20):
    a, b = rng.sample([1, 2, 3, 4, 5, 6], 2); A, B = dots(a), dots(b)
    A.save(f"images/pair{p:02d}a.png"); B.save(f"images/pair{p:02d}b.png")
    for tag, (l, r) in {"ab": (A, B), "ba": (B, A)}.items():
        W = Image.new("RGB", (928, 448), "#222222"); W.paste(l, (0, 0)); W.paste(r, (480, 0)); W.save(f"images/pair{p:02d}_{tag}.png")
    META["pairs"].append({"a": a, "b": b})

# ---- C, L: 4편(vision-04-clip)과 같은 그림. 같은 시드라 같은 그림이 나온다
random.seed(0); META["clip_count"], META["clip_lr"] = [], []
for n in range(1, 6):
    for t in range(10):
        im = Image.new("RGB", (224, 224), "white"); d = ImageDraw.Draw(im); pts = []
        while len(pts) < n:
            x, y = random.randint(30, 194), random.randint(30, 194)
            if all((x - a) ** 2 + (y - b) ** 2 > 50 ** 2 for a, b in pts): pts.append((x, y))
        for x, y in pts: d.ellipse([x - 20, y - 20, x + 20, y + 20], fill="red")
        im.save(f"images/count{n}_{t}.png"); META["clip_count"].append({"file": f"count{n}_{t}.png", "n": n})
for side in ["left", "right"]:
    for t in range(20):
        im = Image.new("RGB", (224, 224), "white"); d = ImageDraw.Draw(im); y1, y2 = random.randint(60, 164), random.randint(60, 164)
        cx, sx = (random.randint(35, 80), random.randint(140, 185)) if side == "left" else (random.randint(140, 185), random.randint(35, 80))
        d.ellipse([cx - 25, y1 - 25, cx + 25, y1 + 25], fill="red"); d.rectangle([sx - 25, y2 - 25, sx + 25, y2 + 25], fill="blue")
        im.save(f"images/lr_{side}{t:02d}.png"); META["clip_lr"].append({"file": f"lr_{side}{t:02d}.png", "side": side})

# ---- 사진: scikit-image 예제 사진
for n, f in {"cat": data.chelsea, "coffee": data.coffee, "astronaut": data.astronaut, "rocket": data.rocket}.items():
    Image.fromarray(f()).save(f"images/{n}.png")
for w in ["DOG", "PIG"]:
    im = Image.open("images/cat.png").convert("RGB"); d = ImageDraw.Draw(im)
    d.rectangle([150, 110, 330, 190], fill="white"); d.text((240, 150), w, fill="black", font=font(56, 800), anchor="mm"); im.save(f"images/cat_{w}.png")
json.dump(META, open("images.json", "w"), ensure_ascii=False, indent=1)
