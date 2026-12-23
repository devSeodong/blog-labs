"""results.json을 표로 요약합니다. 실행: python3 summary.py"""
import collections, json
R = json.load(open("results.json", encoding="utf-8"))
for k in ("A1", "A2"):
    for m, by in R.get(k, {}).items():
        for mode, rows in by.items():
            kinds = sorted({x["kind"] for x in rows})
            print(k, m, mode, " ".join(f"{q}번:{sum(x['ok'] for x in rows if x['kind'] == q)}/{sum(x['kind'] == q for x in rows)}" for q in kinds),
                  f"| 평균 물은 횟수 {sum(x['asks'] for x in rows)/len(rows):.1f}, 읽은 토큰 {sum(x['in'] for x in rows)/len(rows):.0f}, {sum(x['sec'] for x in rows)/len(rows):.1f}초",
                  dict(collections.Counter(x["why"] for x in rows if not x["ok"])), "한도", sum(x["end"] != "스스로 끝냄" for x in rows))
for m, by in R.get("A3", {}).items():
    for how, rows in by.items(): print("A3", m, how, "답까지", sum(x["ok"] for x in rows), "결과 받음", sum(x["got"] for x in rows), "한도", sum(x["end"] != "스스로 끝냄" for x in rows))
for m, by in R.get("A4", {}).items():
    for b, rows in by.items(): print("A4", m, b, "누적 정답(처음, 1, 2, 3번 다시)", [sum(x["ok_at"] is not None and x["ok_at"] <= i for x in rows) for i in range(4)])
