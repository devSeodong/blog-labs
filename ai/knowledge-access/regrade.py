"""자동 채점을 답을 직접 읽고 바로잡는다. python3 regrade.py
기준: 물은 것에 대한 최종 답이 맞으면 맞음. 여러 개를 물으면 모두 있어야 맞음. 자료에 없는 것을 물으면 없다고 해야 맞음.
중간 설명이 틀려도 물은 것의 답이 맞으면 맞음(그래서 정답 수에는 우연히 맞은 것도 들어 있음)."""
import json

FIX = {   # (방식, 문항 번호): (맞음 여부, 이유)
    ("sparse", 32): (False, "판단할 수 없다고 답함. 정답은 투자할 수 없음"),
    ("sparse", 33): (True, "금지된다고 바르게 답함"),
    ("dense", 32): (False, "판단할 수 없다고 답함"),
    ("dense", 34): (False, "이사회 승인에 더해 팀장 승인도 필요하다고 답함"),
    ("dense", 40): (False, "온새미데이터를 공급사라고 답함. 방향이 반대"),
    ("hybrid_rag", 32): (False, "투자할 수 있다고 답함"),
    ("hybrid_rag", 33): (True, "금지된다고 바르게 답함"),
    ("hybrid_rag", 40): (False, "온새미데이터를 공급사라고 답함. 방향이 반대"),
    ("hybrid_rag", 42): (False, "숫자를 적고도 자료에 답이 없다고 결론 냄"),
    ("cag", 32): (False, "투자할 수 있다고 답함"),
    ("cag", 47): (True, "자료에 언급이 없다고 바르게 답함"),
    ("graph_rag", 34): (False, "이사회와 투자심사위원회가 모두 승인해야 한다고 답함. 정답은 이사회"),
    ("corrective", 32): (False, "이사회 승인이 필요하다고도, 투자할 수 없다고도 답해 결론이 없음"),
    ("corrective", 33): (True, "금지된다고 바르게 답함"),
    ("agentic", 45): (True, "정보가 없다고 바르게 답함"),
}
for name in sorted({m for m, _ in FIX}):
    p = f"out/{name}.json"
    d = json.load(open(p))
    for r in d:
        r.setdefault("auto", r["ok"])
        if (name, r["n"]) in FIX:
            r["ok"], r["why"] = FIX[name, r["n"]]
    json.dump(d, open(p, "w"), ensure_ascii=False, indent=1)
    print(name, "자동", sum(r["auto"] for r in d), "→ 읽고 채점", sum(r["ok"] for r in d))
