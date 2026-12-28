"""python run.py [방식 이름 ...]  방식마다 48문항을 풀고 out/<방식>.json에 쓴다."""
import json
import re
import sys
import time

from data import Q
from methods import METHODS, hybrid, hybrid_rerank, bm25, vector, top, route, long_context


def grade(kind, a, want, ban):
    if kind == "없음":
        return bool(re.search(r"모름|알 수 없|없습니다|나와 있지|나오지 않|확인할 수 없|언급되지|명시되", a))
    return all(any(o in a for o in w.split("|")) for w in want) and not any(b in a for b in ban)


def solve(name, qs):
    out = []
    for n, (kind, q, want, gold, ban) in enumerate(qs, 1):
        t = time.time()
        a, ids, m, log = METHODS[name](q)
        out.append(dict(n=n, kind=kind, q=q, answer=a, ok=grade(kind, a, want, ban), gold=gold, shown=ids if name != "cag" else "all",
                        cited=sorted(set(re.findall(r"[NFRSC]\d{1,2}(?:-\d+)?", a))), wall=round(time.time() - t, 2), **m.as_dict(), log=log))
        json.dump(out, open(f"out/{name}.json", "w"), ensure_ascii=False, indent=1)
    print(name, sum(r["ok"] for r in out), "/", len(out), f"{sum(r['wall'] for r in out):.0f}초", flush=True)


if __name__ == "__main__":
    for a in sys.argv[1:] or ["retrieval", *METHODS, "route", "long"]:
        if a == "retrieval":   # 언어 모델 없이 검색만: 정답 자료를 상위 5건 안에 얼마나 담았나
            r = []
            for kind, q, _, gold, _ in Q:
                r.append(dict(kind=kind, q=q, gold=gold, sparse=top(bm25(q)), dense=top(vector(q)), hybrid=hybrid(q)[:5], rerank=hybrid_rerank(q)))
            json.dump(r, open("out/retrieval.json", "w"), ensure_ascii=False, indent=1)
        elif a == "route":
            r = []
            for kind, q, *_ in Q:
                w, m = route(q)
                r.append(dict(kind=kind, q=q, way=w, **m.as_dict()))
            json.dump(r, open("out/route.json", "w"), ensure_ascii=False, indent=1)
        elif a == "long":      # 캐시 없이 매번 전부 읽히면: 유형마다 한 문항만 재고, 답이 캐시를 쓴 경우와 같은지 본다
            r = []
            for kind, q, *_ in Q[::6]:
                x, _, m, _ = long_context(q)
                r.append(dict(kind=kind, q=q, answer=x, **m.as_dict()))
                json.dump(r, open("out/long_context.json", "w"), ensure_ascii=False, indent=1)
        else:
            solve(a, Q)
