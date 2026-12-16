"""캡처용: 같은 안내문을 '요약해 줘'와 4칸 프롬프트로 Qwen에 보내고 답과 글자 수를 보여 준다."""
import json, urllib.request
import os
exec(open("experiments.py", encoding="utf-8").read().split("# ---------- C")[0].replace('LOG = open("log.txt", "w", encoding="utf-8")', "LOG = open(os.devnull, 'w')"))
d = DOCS[0]
for name in ("기본", "4칸 전부"):
    o = chat("qwen2.5:7b", AB[name](d["text"]), n=300)
    s = score_ab(o, d["need"])
    print(f"\n=== {name} ===\n{o}\n--> {s['len']}자 | 150자 이내 {'O' if s['len_ok'] else 'X'} | 날짜·장소·인원 {'O' if s['need_ok'] else 'X'}")
