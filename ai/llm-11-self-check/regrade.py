"""저장해 둔 D3 코드를 coding.py의 입력으로 다시 채점합니다. 13번 '평균 점수'의 채점용 입력에 점수가 3개인 경우가 빠져 있어 나중에 넣었기 때문입니다.
모델을 다시 부르지 않고 저장된 코드만 실행합니다. 실행: python3 regrade.py"""
import json
from pathlib import Path
import coding as C
P = Path(__file__).resolve().parent / "results.json"; R = json.load(open(P, encoding="utf-8"))
for r in R["D3"]:
    i = r["id"]; go = lambda t: C.run(i, C.code_of(t)); r["first_run"] = go(r["first"]); ok = C.passed(r["first_run"])
    if ok != r["first_ok"]: print(i, r["name"], "첫 코드", r["first_ok"], "→", ok)
    r["first_ok"] = ok
    for how in ("다시 보게 함", "새 대화의 검토", "실행 결과를 알려 줌"):
        rs = r["first_run"]
        for l in r[how]["log"]:
            if l["text"]: rs = go(l["text"])
            l["ok"] = C.passed(rs)
        r[how]["run"], ok = rs, C.passed(rs)
        if ok != r[how]["ok"]: print(i, r["name"], how, r[how]["ok"], "→", ok)
        r[how]["ok"] = ok
json.dump(R, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
