"""results.json을 채점해 표로 보여 줍니다. 실행: python score.py"""
import json

from bench import METHODS, right
from make_pdfs import KINDS

READ = ["찾기", "빈칸", "거꾸로", "합친 칸"]                          # 적힌 값을 그대로 찾는 문제. '비교'는 따로 셉니다


def table(rows, types):
    print("".ljust(8) + "".join(k.rjust(9) for k in KINDS))
    for m in METHODS:
        cells = []
        for k in KINDS:
            hit = [r["ok"] for r in rows if r["method"] == m and r["kind"] == k and r["type"] in types]
            cells.append(f"{sum(hit)}/{len(hit)}" if hit else "-")
        print(m.ljust(8) + "".join(c.rjust(9) for c in cells))


if __name__ == "__main__":
    docs, rows = json.load(open("questions.json"))["docs"], json.load(open("results.json"))
    for r in rows:
        r["ok"] = right(r["answer"], r["a"], docs[r["doc"]]["rows"])
    json.dump(rows, open("results.json", "w"), ensure_ascii=False, indent=0)
    for name, types in [("적힌 값 찾기", READ), ("가장 큰 값 고르기", ["비교"]), ("빈칸 문제만", ["빈칸"])]:
        print(f"[{name}]")
        table(rows, types)
