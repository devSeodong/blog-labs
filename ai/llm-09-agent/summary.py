"""results.json을 표로 요약합니다. 실행: python3 summary.py"""
import collections, json
R = json.load(open("results.json", encoding="utf-8"))
# 글자 그대로는 다르지만 뜻이 맞는 답("배송 완료" → "배송 상태가 완료")은 손으로 맞음 처리했습니다
HAND = [["llama3.2:3b", "반복이라고 알려 줌", 1130], ["llama3.2:3b", "반복이면 도구를 뺌", 1448]]
for k in ("A1", "A2"):
    for m, by in R.get(k, {}).items():
        for mode, rows in by.items():
            kinds = sorted({x["kind"] for x in rows})
            print(k, m, mode, " ".join(f"{q}번:{sum(x['ok'] for x in rows if x['kind'] == q)}/{sum(x['kind'] == q for x in rows)}" for q in kinds),
                  f"| 평균 물은 횟수 {sum(x['asks'] for x in rows)/len(rows):.1f}, 읽은 토큰 {sum(x['in'] for x in rows)/len(rows):.0f}, {sum(x['sec'] for x in rows)/len(rows):.1f}초",
                  dict(collections.Counter(x["why"] for x in rows if not x["ok"])), "한도", sum(x["end"] != "스스로 끝냄" for x in rows))
for m, by in R.get("A3", {}).items():
    for how, rows in by.items(): print("A3", m, how, "답까지", sum(x["ok"] or [m, how, x["no"]] in HAND for x in rows), "결과 받음", sum(x["got"] for x in rows), "한도", sum(x["end"] != "스스로 끝냄" for x in rows))
for m, by in R.get("A4", {}).items():
    for b, rows in by.items():
        f = [x for x in rows if not x["first_ok"]]; o = [x for x in rows if x["first_ok"]]
        print("A4", m, b, f"처음 실패 {len(f)}개 중 고침: 1번째 {sum(x['log'][1][0] for x in f)}, 2번째까지 {sum(x['ok'] for x in f)} | 처음 성공 {len(o)}개 중 망침 {sum(not x['ok'] for x in o)}")
