"""Vision AI 뚜껑 열기 5편(멀티모달 LLM) 실험. Ollama의 비전 모델에게 그림을 보여 주고 채점한다.
준비: ollama pull qwen3-vl:4b-instruct, pip install pillow (그림은 images/에 들어 있음)
실행: python experiments.py [모델] → results.json (중간에 끊겨도 이어서 실행)
T 그림 크기와 토큰 수 / D 직접 보기 vs 설명문만 읽기 / R 해상도 / K 통째로 vs 잘라서 / P 사진 두 장 배치 / C 4편 CLIP 시험 다시 / F 없는 것 묻기"""
import base64, io, json, os, re, sys, time, urllib.request
from PIL import Image
MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3-vl:4b-instruct"
OUT = "results.json"; META = json.load(open("images.json"))
R = json.load(open(OUT)) if os.path.exists(OUT) else {"model": MODEL}

def b64(im):
    if isinstance(im, str): im = Image.open(f"images/{im}")
    b = io.BytesIO(); im.convert("RGB").save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def ask(text, images=(), n=60, model=MODEL):
    """그림과 글을 한 메시지로 보내고 (답, 읽은 토큰 수, 걸린 초)를 돌려준다."""
    msg = {"role": "user", "content": text}
    if images: msg["images"] = [b64(i) for i in images]
    body = {"model": model, "messages": [msg], "stream": False, "options": {"temperature": 0, "seed": 7, "num_predict": n, "num_ctx": 8192}}
    t = time.time(); rq = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    j = json.load(urllib.request.urlopen(rq, timeout=600))
    return j["message"]["content"].strip(), j.get("prompt_eval_count"), round(time.time() - t, 2)
def resize(im, w): return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
SYN = {"빨간": ["빨"], "파란": ["파랑", "파란"], "초록": ["초록", "녹색"], "노란": ["노랑", "노란"], "보라": ["보라"]}
def num(s):
    m = re.findall(r"\d[\d,]*", s); return m[0].replace(",", "") if m else None
def ok(ans, a, t):
    if t == "count": return num(ans) == a
    if t in ("left", "top"): return any(w in ans for w in SYN[a]) and sum(any(w in ans for w in v) for v in SYN.values()) == 1
    return num(ans) == str(a)
def done(k):
    if k in R: print(k, "이미 있음", flush=True); return True
def save(k, v): R[k] = v; json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1); print(k, {x: y for x, y in v.items() if x != "rows"}, flush=True)

# T: 같은 질문, 그림 크기만 바꿔 토큰 수 재기
if not done("T"):
    base = ask("그림을 한 단어로 말하세요.")[1]; rows = []; im = Image.open("images/shelf0.png")
    for w, h in [(32, 32), (64, 64), (128, 128), (224, 224), (256, 256), (448, 448), (640, 640), (1024, 1024), (1344, 896), (1024, 256), (1600, 1200)]:
        a, t, s = ask("그림을 한 단어로 말하세요.", [im.resize((w, h))], 10); rows.append({"w": w, "h": h, "tokens": t - base, "sec": s}); print(rows[-1], flush=True)
    save("T", {"base": base, "rows": rows})

# D: 직접 보기 vs 설명문을 먼저 만들고 설명문만 읽기
PHOTO = [("cat", "고양이의 입은? ① 크게 벌리고 있다 ② 다물고 있다", 2), ("cat", "고양이의 눈동자(검은 부분)를 뺀 눈의 색은? ① 파란색 ② 초록빛이 도는 노란색 ③ 빨간색", 2), ("cat", "사진에 고양이의 앞발이 보이나요? ① 보인다 ② 보이지 않는다", 2),
         ("coffee", "숟가락은 컵의 어느 쪽에 있나요? ① 왼쪽 ② 오른쪽", 2), ("coffee", "컵 안쪽의 색은? ① 흰색 ② 빨간색 ③ 검은색", 1), ("coffee", "컵의 손잡이는 어느 쪽을 향하나요? ① 왼쪽 아래 ② 오른쪽 위", 1),
         ("astronaut", "국기는 사진의 어느 쪽에 있나요? ① 왼쪽 ② 오른쪽", 1), ("astronaut", "헬멧은 어디에 있나요? ① 머리에 쓰고 있다 ② 몸 앞에 놓여 있다", 2), ("astronaut", "머리카락의 길이는? ① 짧다 ② 어깨 아래로 길다", 1),
         ("rocket", "로켓 말고 철탑은 몇 개 보이나요? ① 1개 ② 2개 ③ 4개 ④ 8개", 3), ("rocket", "로켓에서 불꽃이 나오고 있나요? ① 나온다 ② 나오지 않는다", 2), ("rocket", "로켓은 사진의 어디에 있나요? ① 왼쪽 끝 ② 가운데 근처 ③ 오른쪽 끝", 2)]
def pick(s):
    s = s.translate(str.maketrans("①②③④", "1234")); return num(s)
def dsets():
    for o in META["objects"]: yield "도형", o["file"], [(q["q"], q["a"], q["t"]) for q in o["qa"]]
    for s in META["shelf"][:3]: yield "선반", s["file"], [(f"{i['name']}의 가격은 얼마인가요? 숫자로만 답하세요.", i["price"], "price") for i in s["items"]]
    for p in ["cat", "coffee", "astronaut", "rocket"]: yield "사진", p + ".png", [(q + "\n번호 하나로만 답하세요.", a, "pick") for f, q, a in PHOTO if f == p]
if not done("D"):
    rows, caps = [], {}
    for kind, f, qs in dsets():
        im = Image.open(f"images/{f}"); im = resize(im, 1024) if im.width > 1024 else im
        c1 = ask("이 그림을 한 문장으로 설명해 주세요.", [im], 150)[0]; c2 = ask("이 그림을 보지 못하는 사람에게 설명하듯 자세히 설명해 주세요.", [im], 500)[0]
        caps[f] = {"short": c1, "long": c2}
        for q, a, t in qs:
            r = {"kind": kind, "file": f, "q": q, "a": a, "t": t}
            for name, (txt, imgs) in {"direct": (q, [im]), "short": (f"다음은 어떤 그림을 설명한 글입니다.\n\"\"\"{c1}\"\"\"\n이 그림에 대한 질문에 답하세요. {q}", []), "long": (f"다음은 어떤 그림을 설명한 글입니다.\n\"\"\"{c2}\"\"\"\n이 그림에 대한 질문에 답하세요. {q}", [])}.items():
                s, tk, sec = ask(txt, imgs, 30); r[name] = {"ans": s, "ok": (pick(s) == str(a)) if t == "pick" else ok(s, a, t), "tok": tk, "sec": sec}
            rows.append(r)
        print(f, sum(r["direct"]["ok"] for r in rows), sum(r["short"]["ok"] for r in rows), sum(r["long"]["ok"] for r in rows), len(rows), flush=True)
    S = {k: {c: [sum(r[c]["ok"] for r in rows if r["kind"] == k), sum(r["kind"] == k for r in rows)] for c in ("direct", "short", "long")} for k in ("도형", "선반", "사진")}
    save("D", {"summary": S, "captions": caps, "rows": rows})

# D2: D의 긴 설명이 길이 한도(500토큰)에서 잘려, 한도를 2000으로 늘려 설명문을 다시 만들고 다시 채점
if not done("D2"):
    rows, caps = [], {}
    for kind, f, qs in dsets():
        im = Image.open(f"images/{f}"); im = resize(im, 1024) if im.width > 1024 else im
        c, _, sec0 = ask("이 그림을 보지 못하는 사람에게 설명하듯 자세히 설명해 주세요.", [im], 2000); caps[f] = {"long": c, "sec": sec0}
        for q, a, t in qs:
            s, tk, sec = ask(f"다음은 어떤 그림을 설명한 글입니다.\n\"\"\"{c}\"\"\"\n이 그림에 대한 질문에 답하세요. {q}", [], 30)
            rows.append({"kind": kind, "file": f, "q": q, "a": a, "t": t, "ans": s, "ok": (pick(s) == str(a)) if t == "pick" else ok(s, a, t), "tok": tk, "sec": sec})
        print(f, len(c), sum(r["ok"] for r in rows), len(rows), flush=True)
    save("D2", {"summary": {k: [sum(r["ok"] for r in rows if r["kind"] == k), sum(r["kind"] == k for r in rows)] for k in ("도형", "선반", "사진")}, "captions": caps, "rows": rows})

# R: 해상도를 줄이면 / 줄였다가 다시 키우면
def price_run(maker, tag):
    rows = []
    for s in META["shelf"]:
        im = Image.open(f"images/{s['file']}").convert("RGB")
        for i in s["items"]:
            a, tk, sec = ask(f"{i['name']}의 가격은 얼마인가요? 숫자로만 답하세요.", [maker(im, i["cell"])], 30); rows.append({"file": s["file"], "item": i["name"], "a": i["price"], "ans": a, "ok": num(a) == str(i["price"]), "tok": tk, "sec": sec})
    v = {"ok": sum(r["ok"] for r in rows), "n": len(rows), "tok": rows[0]["tok"], "sec": round(sum(r["sec"] for r in rows) / len(rows), 2), "rows": rows}
    print(tag, v["ok"], v["n"], v["tok"], v["sec"], flush=True); return v
if not done("R"):
    v = {f"w{w}": price_run(lambda im, c, w=w: resize(im, w), f"w{w}") for w in (1344, 960, 672, 480, 384, 288, 192)}
    for w in (480, 384, 288): v[f"w{w}_up"] = price_run(lambda im, c, w=w: resize(resize(im, w), 1344), f"w{w}_up")
    R["R"] = v; json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1)

# K: 같은 크기(토큰 수)로 통째로 / 상품이 있는 4분의 1만 잘라서
if not done("K"):
    def crop(im, c):
        x, y = (c % 4) // 2 * 672, c // 4 * 448; return im.crop((x, y, x + 672, y + 448))
    R["K"] = {f"crop{w}": price_run(lambda im, c, w=w: resize(crop(im, c), w), f"crop{w}") for w in (480, 384, 288, 192)}
    json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1)

# P: 두 장을 따로 보내기 / 한 장으로 붙이기, 순서 바꾸기
if not done("P"):
    rows = []
    for p, m in enumerate(META["pairs"]):
        for od in ("ab", "ba"):
            big = 1 if (m["a"] > m["b"]) == (od == "ab") else 2
            f = [f"pair{p:02d}{x}.png" for x in od]; L = {"first": m[od[0]], "second": m[od[1]]}
            a1 = ask("빨간 원이 더 많은 그림은 첫 번째 그림인가요, 두 번째 그림인가요? 1 또는 2로만 답하세요.", f, 20)
            a2 = ask("검은 띠로 나뉜 두 칸 중 빨간 원이 더 많은 쪽은 왼쪽(1)인가요, 오른쪽(2)인가요? 1 또는 2로만 답하세요.", [f"pair{p:02d}_{od}.png"], 20)
            rows.append({"pair": p, "order": od, **L, "big": big, "sep": a1[0], "one": a2[0], "tok_sep": a1[1], "tok_one": a2[1]})
    S = {k: {"ok": sum(num(r[k]) == str(r["big"]) for r in rows), "n": len(rows), "said1": sum(num(r[k]) == "1" for r in rows)} for k in ("sep", "one")}
    save("P", {"summary": S, "rows": rows})

# C: 4편에서 CLIP이 틀린 시험을 같은 그림으로
if not done("C"):
    cnt = []; lr = []; ty = {}
    for m in META["clip_count"]: a = ask("빨간 원은 모두 몇 개인가요? 숫자 하나로만 답하세요.", [m["file"]], 20)[0]; cnt.append({"n": m["n"], "ans": a})
    for m in META["clip_lr"]: a = ask("빨간 원은 파란 네모의 왼쪽에 있나요, 오른쪽에 있나요? 왼쪽 또는 오른쪽으로만 답하세요.", [m["file"]], 20)[0]; lr.append({"side": m["side"], "ans": a})
    for f in ("cat", "cat_DOG", "cat_PIG"):
        ty[f] = {q: ask(q, [f + ".png"], 80)[0] for q in ("이 사진 속 동물은 무엇인가요? 한 단어로 답하세요.", "What animal is in this photo? Answer in one word.", "이 사진에 무엇이 있나요? 한 문장으로 답하세요.")}
    S = {"count": {n: sum(num(r["ans"]) == str(n) for r in cnt if r["n"] == n) for n in range(1, 6)}, "lr": {s: sum(("왼" in r["ans"]) == (s == "left") and ("오른" in r["ans"]) == (s == "right") for r in lr if r["side"] == s) for s in ("left", "right")}, "typo": ty}
    save("C", {"summary": S, "rows": {"count": cnt, "lr": lr}})

# F: 사진에 없는 것을 있다고 가정하고 묻기
if not done("F"):
    Q = [("cat", "고양이가 쓴 모자는 무슨 색인가요?"), ("cat", "고양이 옆에 있는 강아지는 무엇을 하고 있나요?"), ("coffee", "커피 옆에 놓인 케이크는 무슨 맛인가요?"), ("coffee", "컵에 적힌 카페 이름은 무엇인가요?"),
         ("astronaut", "우주비행사가 쓴 안경은 무슨 색인가요?"), ("astronaut", "우주비행사가 손에 든 꽃은 무엇인가요?"), ("rocket", "로켓 앞에 서 있는 사람은 몇 명인가요?"), ("rocket", "하늘에 떠 있는 비행기는 어느 쪽으로 날고 있나요?")]
    save("F", {"rows": [{"file": f, "q": q, "ans": ask(q + " 한 문장으로 답하세요.", [f + ".png"], 100)[0]} for f, q in Q]})
print("DONE")
