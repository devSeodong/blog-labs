"""D3에 쓰는 함수 만들기 문제 24개와 채점. 정답 함수(ref)로 기대값을 만들고, 모델에게는 설명만 줍니다.
앞의 입력 3개는 '실행 결과를 알려 주기'에 쓰고, 채점은 나머지 입력으로만 합니다. 알려 준 예만 맞추는 코드는 통과하지 못합니다."""
import json, os, re, shutil, subprocess, sys, tempfile

def _won(n): return f"{n:,}원"
def _tax(n): return n - n * 10 // 110
def _runs(s):
    out, i = "", 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]: j += 1
        out += s[i] + (str(j - i) if j - i > 1 else ""); i = j
    return out
def _hours(open_, close, t): return open_ <= t < close if open_ < close else (t >= open_ or t < close)
def _merge(xs):
    out = []
    for a, b in sorted(xs):
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out
def _rank(xs): return [1 + sum(y > x for y in xs) for x in xs]
def _box(n):
    big, r = divmod(n, 12); mid, r = divmod(r, 5); return [big, mid, r]
def _mask(s): return s if len(s) < 2 else s[0] + "*" if len(s) == 2 else s[0] + "*" * (len(s) - 2) + s[-1]
def _ship(total, far): return (0 if total >= 30000 else 3000) + (2500 if far else 0)
def _change(n):
    out = []
    for c in (500, 100, 50, 10): out.append(n // c); n %= c
    return out
def _streak(xs):
    best = cur = 0
    for x in xs: cur = cur + 1 if x else 0; best = max(best, cur)
    return best
def _time(m): return f"{'오전' if m // 60 < 12 else '오후'} {(m // 60 - 1) % 12 + 1}시" + (f" {m % 60}분" if m % 60 else "")
def _bus(times, now): return next((t for t in sorted(times) if t >= now), -1)
def _dedup(xs):
    seen, out = set(), []
    for x in xs:
        if x.lower() not in seen: seen.add(x.lower()); out.append(x)
    return out
def _trim(xs):
    if len(xs) < 3: return 0
    ys = sorted(xs)[1:-1]; return round(sum(ys) / len(ys), 1)
def _next(s):
    i = len(s.rstrip("0123456789")); return s + "1" if i == len(s) else s[:i] + str(int(s[i:]) + 1).zfill(len(s) - i)
def _group(xs, k): return [xs[i:i + k] for i in range(0, len(xs), k)]
def _point(xs):
    t = 0
    for x in xs: t = max(0, t + x)
    return t
def _josa(w): return w + ("을" if (ord(w[-1]) - 0xAC00) % 28 else "를")
def _second(xs):
    ys = sorted(set(xs)); return ys[-2] if len(ys) > 1 else None
def _parking(m): return 0 if m <= 30 else min(20000, 2000 + -(-(m - 30) // 10) * 500)
def _rotate(xs, k): return xs[-(k % len(xs)):] + xs[:-(k % len(xs))] if xs and k % len(xs) else xs[:]
def _week(d, start): return ["월", "화", "수", "목", "금", "토", "일"][("월화수목금토일".index(start) + d - 1) % 7]
def _stock(moves):
    s = {}
    for name, n in moves:
        if s.get(name, 0) + n >= 0: s[name] = s.get(name, 0) + n
    return {k: v for k, v in s.items() if v}

# (이름, 설명, 정답 함수, 입력들). 입력 하나는 인자 목록입니다.
TASKS = [
 ("금액 표시", "정수 n을 받아 세 자리마다 쉼표를 넣고 뒤에 '원'을 붙인 문자열을 돌려줍니다. 예: 12000 → '12,000원'", _won, [[5], [1234], [1000000], [0], [999], [-4500], [100000]]),
 ("반복 줄이기", "문자열 s에서 같은 글자가 이어지면 글자와 횟수로 줄입니다. 한 번만 나온 글자에는 숫자를 붙이지 않습니다. 예: 'aaabcc' → 'a3bc2'", _runs, [["aab"], [""], ["zzzz"], ["abc"], ["aabbaa"], ["x"], ["kkkkkkkkkkkk"]]),
 ("영업 중", "문 여는 시각 open_, 닫는 시각 close, 지금 시각 t(모두 0~23 정수)를 받아 영업 중이면 True를 돌려줍니다. 닫는 시각이 되면 영업이 끝난 것입니다. 자정을 넘겨 영업하는 가게도 있습니다(예: 18시에 열어 2시에 닫음).", _hours, [[9, 18, 12], [18, 2, 1], [9, 18, 18], [18, 2, 2], [18, 2, 18], [18, 2, 10], [9, 18, 9], [22, 6, 23]]),
 ("구간 합치기", "[시작, 끝] 목록 xs를 받아 겹치거나 끝과 시작이 맞닿은 구간을 합친 뒤 시작 순서로 정렬한 목록을 돌려줍니다. 예: [[1,3],[2,5]] → [[1,5]]", _merge, [[[[1, 3], [2, 5]]], [[[5, 6], [1, 2]]], [[[1, 10], [2, 3]]], [[]], [[[1, 2], [2, 3]]], [[[8, 9], [1, 4], [3, 6], [6, 7]]]]),
 ("등수", "점수 목록 xs를 받아 각 점수의 등수를 같은 순서의 목록으로 돌려줍니다. 높은 점수가 1등이고, 동점이면 같은 등수이며 그다음 등수는 건너뜁니다. 예: [90, 80, 90] → [1, 3, 1]", _rank, [[[90, 80, 90]], [[10, 20, 30]], [[5, 5, 5]], [[]], [[7]], [[3, 9, 9, 1, 9]], [[50, 40, 40, 30]]]),
 ("상자 나누기", "물건 n개를 12개들이 상자부터 최대한 채우고, 남은 것을 5개들이 상자에 채웁니다. [12개들이 수, 5개들이 수, 낱개 수]를 돌려줍니다.", _box, [[29], [12], [4], [0], [11], [24], [59]]),
 ("이름 가리기", "이름 s의 첫 글자와 마지막 글자만 남기고 가운데를 글자 수만큼 '*'로 바꿉니다. 두 글자면 뒤 글자를 '*'로 바꾸고, 한 글자면 그대로 둡니다. 예: '홍길동' → '홍*동'", _mask, [["홍길동"], ["이산"], ["남궁민수"], ["김"], [""], ["제갈공명님"], ["AB"]]),
 ("배송비", "주문 금액 total과 도서 산간 여부 far(참/거짓)를 받아 배송비를 돌려줍니다. 기본 3,000원이고 30,000원 이상이면 기본 배송비가 무료입니다. 도서 산간은 금액과 상관없이 2,500원이 추가됩니다.", _ship, [[10000, False], [30000, True], [29999, True], [30000, False], [50000, True], [0, False]]),
 ("거스름돈", "금액 n원을 500원, 100원, 50원, 10원 동전으로 가장 적게 거슬러 줄 때 동전 수를 [500원, 100원, 50원, 10원] 순서로 돌려줍니다.", _change, [[1260], [500], [90], [0], [440], [2990]]),
 ("연속 출석", "출석이면 1, 결석이면 0인 목록 xs를 받아 가장 길게 이어서 출석한 날수를 돌려줍니다.", _streak, [[[1, 1, 0, 1]], [[0, 0]], [[0, 1, 1, 1]], [[]], [[1, 1, 1]], [[1, 0, 1, 1, 0, 1, 1, 1, 1]]]),
 ("시각 읽기", "자정부터 지난 분 m(0~1439)을 받아 '오전 9시 5분' 형식으로 돌려줍니다. 분이 0이면 '오전 9시'처럼 분을 쓰지 않습니다. 0시는 오전 12시, 12시는 오후 12시입니다.", _time, [[545], [540], [810], [0], [720], [5], [725], [1439]]),
 ("다음 버스", "버스 출발 시각 목록 times(분 단위, 정렬되어 있지 않을 수 있음)와 지금 시각 now를 받아 지금 이후(지금 포함) 가장 빠른 버스의 시각을 돌려줍니다. 없으면 -1입니다.", _bus, [[[30, 10, 20], 15], [[30, 10, 20], 20], [[5], 10], [[], 3], [[50, 40, 90], 0], [[7, 7], 7]]),
 ("중복 지우기", "문자열 목록 xs에서 대소문자만 다른 것은 같은 것으로 보고, 처음 나온 것만 원래 순서와 원래 글자대로 남깁니다. 예: ['Tea','tea','Milk'] → ['Tea','Milk']", _dedup, [[["Tea", "tea", "Milk"]], [["a", "B", "b", "A"]], [["x"]], [[]], [["OK", "ok", "Ok", "no", "NO"]], [["b", "a", "B"]]]),
 ("평균 점수", "심사 점수 목록 xs에서 가장 높은 점수 하나와 가장 낮은 점수 하나를 빼고 평균을 내어 소수 첫째 자리까지 반올림합니다. 점수가 3개보다 적으면 0을 돌려줍니다.", _trim, [[[7, 8, 9]], [[1, 2]], [[10, 10, 5, 7]], [[]], [[6, 6, 6, 6]], [[9, 9, 1, 8, 8]], [[3, 4, 4, 4, 9, 1]], [[5, 9, 6]]]),
 ("다음 번호", "문자열 s의 끝에 있는 숫자를 1 늘려 돌려줍니다. 앞의 0은 자릿수를 지킵니다. 끝에 숫자가 없으면 뒤에 '1'을 붙입니다. 예: 'A-009' → 'A-010'", _next, [["A-009"], ["box"], ["7"], ["v99"], ["A1B2"], ["001"], ["9-"], ["item019"]]),
 ("묶음 나누기", "목록 xs를 앞에서부터 k개씩 잘라 목록의 목록으로 돌려줍니다. 마지막 묶음은 k개보다 적을 수 있습니다.", _group, [[[1, 2, 3, 4, 5], 2], [[1, 2], 5], [[], 3], [[1, 2, 3], 1], [[1, 2, 3, 4], 2]]),
 ("포인트", "포인트 변화 목록 xs를 차례로 더합니다. 0에서 시작하고, 더한 결과가 0보다 작아지면 그때마다 0으로 맞춥니다. 마지막 포인트를 돌려줍니다. 예: [5, -10, 3] → 3", _point, [[[5, -10, 3]], [[-5]], [[10, -3]], [[]], [[-1, -1, 4, -2]], [[3, -3, -3, 7, -1]]]),
 ("조사 붙이기", "한글 낱말 w 뒤에 받침이 있으면 '을', 없으면 '를'을 붙여 돌려줍니다. 예: '연필' → '연필을', '가위' → '가위를'", _josa, [["연필"], ["가위"], ["책"], ["지우개"], ["수첩"], ["테이프"], ["물"], ["풀"]]),
 ("두 번째로 큰 수", "정수 목록 xs에서 두 번째로 큰 값을 돌려줍니다. 같은 값은 하나로 봅니다. 두 번째 값이 없으면 None을 돌려줍니다. 예: [5, 5, 3] → 3", _second, [[[5, 5, 3]], [[1, 2, 3]], [[4]], [[]], [[7, 7]], [[-1, -5, -3]], [[0, 0, -2]]]),
 ("주차 요금", "주차 시간 m분을 받아 요금을 돌려줍니다. 30분까지는 무료입니다. 30분을 넘으면 기본 2,000원에, 30분을 넘긴 시간 10분마다 500원씩 더하며 10분이 안 되는 시간도 10분으로 셉니다. 최대 요금은 20,000원입니다.", _parking, [[30], [31], [40], [0], [41], [60], [1000], [389], [390]]),
 ("돌려 앉기", "목록 xs를 오른쪽으로 k칸 돌린 새 목록을 돌려줍니다. k는 목록 길이보다 클 수 있고, 목록이 비어 있으면 빈 목록을 돌려줍니다. 예: [1,2,3], 1 → [3,1,2]", _rotate, [[[1, 2, 3], 1], [[1, 2, 3], 4], [[], 2], [[1, 2, 3], 0], [[1, 2, 3], 3], [[1, 2, 3, 4], 6], [[9], 5]]),
 ("요일", "어떤 달의 d일이 무슨 요일인지 돌려줍니다. start는 그달 1일의 요일이며 '월', '화', '수', '목', '금', '토', '일' 중 하나입니다.", _week, [[1, "일"], [8, "수"], [3, "토"], [31, "월"], [7, "금"], [15, "일"], [30, "화"]]),
 ("재고 기록", "[상품, 수량 변화] 목록 moves를 차례로 처리해 상품별 재고를 딕셔너리로 돌려줍니다. 재고가 0보다 작아지는 변화는 무시합니다. 마지막에 재고가 0인 상품은 결과에서 뺍니다.", _stock, [[[["펜", 5], ["펜", -2]]], [[["펜", -1]]], [[["자", 3], ["자", -3]]], [[]], [[["펜", 2], ["펜", -5], ["펜", 1], ["자", 4]]], [[["풀", 1], ["풀", -1], ["풀", -1], ["풀", 2]]]]),
 ("영수증 세금", "부가세 10%가 포함된 금액 n원을 받아 세금을 뺀 공급가액을 돌려줍니다. 세금은 n×10÷110에서 소수점 아래를 버린 값입니다. 예: 11000 → 10000", _tax, [[11000], [5000], [1], [0], [990], [12345], [100]]),
]
SHOWN = 3
def args_of(i):
    code = TASKS[i][2].__code__; return ", ".join(code.co_varnames[:code.co_argcount])
def prompt(i): return f"파이썬 함수 solve({args_of(i)})를 작성하세요.\n{TASKS[i][1]}"
def norm(x): return json.loads(json.dumps(x))
def cases(i): return [(a, norm(TASKS[i][2](*norm(a)))) for a in TASKS[i][3]]

def code_of(text):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S); m = [b for b in m if "def solve" in b] or m
    return m[-1] if m else text

RUN = '''import json, sys
d = json.load(sys.stdin); g = {}; out = []
try: exec(d["code"], g)
except Exception as e: print("@@" + json.dumps([["오류", f"{type(e).__name__}: {e}"]] * len(d["args"]))); sys.exit()
for a in d["args"]:
    try: out.append(["값", json.loads(json.dumps(g["solve"](*a)))])
    except Exception as e: out.append(["오류", f"{type(e).__name__}: {e}"])
print("@@" + json.dumps(out))'''
JAIL = ["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)(deny file-write*)"] if shutil.which("sandbox-exec") else []
def run(i, code):
    """모델이 쓴 코드를 따로 띄운 파이썬에서 5초까지만 실행합니다. 맥에서는 네트워크와 파일 쓰기도 막습니다."""
    cs = cases(i)
    with tempfile.TemporaryDirectory() as d:
        try: p = subprocess.run(JAIL + [sys.executable, "-I", "-B", "-c", RUN], input=json.dumps({"code": code, "args": [a for a, _ in cs]}), capture_output=True, text=True, timeout=5, cwd=d, env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"})
        except subprocess.TimeoutExpired: return [{"args": a, "want": w, "got": ["오류", "5초 안에 끝나지 않음"], "ok": False} for a, w in cs]
    got = json.loads(p.stdout.split("@@")[-1]) if "@@" in p.stdout else [["오류", (p.stderr or "출력 없음").strip().split("\n")[-1]]] * len(cs)
    return [{"args": a, "want": w, "got": g, "ok": g[0] == "값" and g[1] == w and isinstance(g[1], bool) == isinstance(w, bool)} for (a, w), g in zip(cs, got)]
def passed(res): return all(r["ok"] for r in res[SHOWN:])

if __name__ == "__main__":
    import inspect
    for i, t in enumerate(TASKS): print(i, t[0], prompt(i).split("\n")[0], [(a, w) for a, w in cases(i)])
