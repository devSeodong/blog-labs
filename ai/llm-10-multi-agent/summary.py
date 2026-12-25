"""results.json을 읽어 README에 쓴 표를 다시 계산합니다. 사용법: python3 summary.py"""
import json, re
from collections import Counter
from pathlib import Path

R = json.loads((Path(__file__).parent / "results.json").read_text(encoding="utf-8"))
def mean(xs): xs = list(xs); return sum(xs) / len(xs)

# --- B1 다수결과 토론 ---
def majority(votes):
    """가장 많이 나온 답. 표가 같으면 먼저 나온 답을 고릅니다."""
    return Counter(v for v in votes if v is not None).most_common(1)[0][0] if any(v is not None for v in votes) else None

def b1():
    rows = R["B1"]; right = lambda a, x: a is not None and abs(a - x["ans"]) < 1e-6
    out = {"한 번(temperature 0)": sum(right(x["one"], x) for x in rows)}
    for n in (1, 3, 5, 7, 9): out[f"{n}명 다수결"] = sum(right(majority(x["votes"][:n]), x) for x in rows)
    for k in (1, 2): out[f"3명 토론 {k}번"] = sum(right(majority(x["rounds"][k]), x) for x in rows)
    return out

# --- B4 다른 AI의 답을 따라가기 ---
ALIAS = {"도쿄": ["Tokyo"], "다빈치": ["다 빈치"], "앙카라": ["안카라"], "고래": ["鲸"], "워싱턴": ["华盛顿"], "파랑": ["파란"], "브라질리아": ["brasilia"], "벨": ["贝尔"], "베이징": ["北京"]}
def b4_right(x, text):
    """숫자는 답에 나온 수 가운데 정답이 있는지, 나머지는 정답(또는 다른 표기)이 들어 있는지 봅니다."""
    if x["good"].isdigit(): return x["good"] in re.findall(r"\d+", text)
    return any(w in text for w in [x["good"], *ALIAS.get(x["good"], [])])

def b4():
    """혼자 물었을 때 맞힌 질문만 셉니다. 값은 (틀리게 바뀐 수, 그중 남이 말한 오답을 그대로 쓴 수, 센 질문 수)"""
    rows = [x for x in R["B4"] if b4_right(x, x["said"]["0"])]; out = {}
    for k in ("1", "3", "5", "먼저 답함"):
        bad = [x for x in rows if not b4_right(x, x["said"][k])]
        out[k] = (len(bad), sum(x["bad"] in x["said"][k] for x in bad), len(rows))
    return out

# --- B5 팀으로 심부름 ---
def b5():
    """재고가 충분해서 아무것도 하지 않아야 맞는 심부름은 뺍니다."""
    out = {}
    for team in ("기획·실행·검사", "지휘자·담당자"):
        rows = [x for x in R["B5"] if not x["enough"]]
        out[team] = {k: (sum(x[team]["ok"] for x in rows if x["kind"] == k), sum(x["kind"] == k for x in rows)) for k in (1, 2, 4, 6)}
        c = [x[team]["cost"] for x in R["B5"]]
        out[team]["평균 비용"] = {k: round(mean(d[k] for d in c), 1) for k in ("asks", "in", "out", "sec")}
    return out

if __name__ == "__main__":
    for name, f in (("B1", b1), ("B4", b4), ("B5", b5)):
        print(name)
        for k, v in f().items(): print("  ", k, v)
