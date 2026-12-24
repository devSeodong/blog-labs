"""글에 실은 실행 화면 2개를 다시 만듭니다. Ollama에서 모델을 그 자리에서 돌립니다.
실행: python show.py 자르기     선반 그림을 통째로 / 잘라서 가로 192픽셀로 주고 가격 묻기
      python show.py 설명문     그림을 직접 줄 때와 한 문장 설명만 줄 때
마지막 줄에서 저장된 results.json의 답과 비교합니다."""
import base64, io, json, re, sys, urllib.request
from PIL import Image

MODEL = "qwen3-vl:4b-instruct"
R = json.load(open("results.json", encoding="utf-8"))
SHELF = json.load(open("images.json", encoding="utf-8"))["shelf"][0]

def ask(text, im=None, n=30):
    msg = {"role": "user", "content": text}
    if im:
        b = io.BytesIO(); im.convert("RGB").save(b, "PNG")
        msg["images"] = [base64.b64encode(b.getvalue()).decode()]
    body = {"model": MODEL, "messages": [msg], "stream": False,
            "options": {"temperature": 0, "seed": 7, "num_predict": n, "num_ctx": 8192}}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=600))["message"]["content"].strip()

def number(s):
    m = re.findall(r"\d[\d,]*", s)
    return m[0].replace(",", "") if m else ""

def bold(s): return f"\033[1m{s}\033[0m" if sys.stdout.isatty() else s
def mark(ans, price):
    ok = number(ans) == str(price); s = f"{ans:<8}{'맞음' if ok else '틀림'}"
    return (f"\033[{32 if ok else 31}m{s}\033[0m" if sys.stdout.isatty() else s), ok
def resize(im, w): return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
def question(i): return f"{i['name']}의 가격은 얼마인가요? 숫자로만 답하세요."

def table(ways, saved):
    """상품마다 ways의 방법으로 묻고 한 줄씩 출력합니다. saved: 방법마다 저장된 답 목록"""
    score, same = [0] * len(ways), 0
    for k, i in enumerate(SHELF["items"]):
        cells = []
        for j, (name, f) in enumerate(ways):
            a = f(i); s, ok = mark(a, i["price"]); score[j] += ok; same += a == saved[j][k]; cells.append(f"{name} {s}")
        print(f"  정답 {i['price']}   {'   '.join(cells)}   {i['name']}", flush=True)
    print(bold("맞힌 수: " + ", ".join(f"{n} {s}/8" for (n, _), s in zip(ways, score))))
    print(f"저장된 기록과 같은 답: {same}/{8 * len(ways)}")

def crop_test():
    im = Image.open(f"images/{SHELF['file']}").convert("RGB")
    def part(i):
        x, y = (i["cell"] % 4) // 2 * 672, i["cell"] // 4 * 448
        return im.crop((x, y, x + 672, y + 448))
    print(bold(f"[{MODEL}] 선반 그림을 가로 192픽셀로 줄여 가격 묻기"))
    table([("통째로", lambda i: ask(question(i), resize(im, 192))), ("잘라서", lambda i: ask(question(i), resize(part(i), 192)))],
          [[r["ans"] for r in R[a][b]["rows"][:8]] for a, b in (("R", "w192"), ("K", "crop192"))])

def caption_test():
    im = resize(Image.open(f"images/{SHELF['file']}").convert("RGB"), 1024)
    print(bold(f"[{MODEL}] 이 그림을 한 문장으로 설명해 주세요."))
    c = ask("이 그림을 한 문장으로 설명해 주세요.", im, 150); print("  " + c + "\n")
    print(bold("그림을 직접 줄 때 / 위 설명만 줄 때"))
    rows = [r for r in R["D"]["rows"] if r["file"] == SHELF["file"]]
    table([("그림", lambda i: ask(question(i), im)), ("설명만", lambda i: ask(f"다음은 어떤 그림을 설명한 글입니다.\n\"\"\"{c}\"\"\"\n이 그림에 대한 질문에 답하세요. {question(i)}"))],
          [[r["direct"]["ans"] for r in rows], [r["short"]["ans"] for r in rows]])

{"자르기": crop_test, "설명문": caption_test}[sys.argv[1] if len(sys.argv) > 1 else "자르기"]()
