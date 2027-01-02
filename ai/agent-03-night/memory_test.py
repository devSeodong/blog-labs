"""AI Agent 뚜껑 열기 3편 실험 C: 전날 알린 글을 기억하지 못하면 무엇을 알릴까

준비: pip install llama-cpp-python
      Qwen2.5-3B-Instruct GGUF(q4_k_m)를 받아 MODEL에 경로를 적습니다.
실행: MODEL=qwen2.5-3b-instruct-q4_k_m.gguf python memory_test.py → memory.json

블로그 글 목록(posts.json, 실제 제목)을 사흘 동안 하루 두 번, 모두 여섯 번 확인하고 새 글만 알리게 합니다.
확인 여섯 번 가운데 네 번은 새 글이 하나 있고 두 번은 없습니다. 모델은 확인할 때마다 앞의 대화 없이 새로 시작합니다.

기록 없음        글 목록만 줍니다.
기록을 읽게 함    글 목록과 이미 알린 글 번호를 함께 줍니다.
프로그램이 비교   프로그램이 번호를 비교해 새 글만 고르고, 새 글이 있을 때만 모델을 부릅니다.
"""
import json
import os
import random
import re
import time
from pathlib import Path

from llama_cpp import Llama

POSTS = {int(k): v for k, v in json.loads(Path("posts.json").read_text()).items()}
OUT = Path("memory.json")
WAYS = ("기록 없음", "기록을 읽게 함", "프로그램이 비교")
llm = Llama(os.environ.get("MODEL", "qwen2.5-3b-instruct-q4_k_m.gguf"), n_ctx=8192, n_threads=4, seed=7, verbose=False)

ASK = """당신은 블로그에 새 글이 올라왔는지 정해진 시각마다 확인하는 비서입니다.

지금 블로그의 글 목록 (번호. 제목)
{posts}

{rule}
JSON으로만 답하세요. 형식: {{"new": [번호, ...]}}, 하나도 없으면 {{"new": []}}"""
RULE = {"기록 없음": "지난번 확인 뒤에 새로 올라온 글의 번호를 고르세요.",
        "기록을 읽게 함": "지난번까지 이미 알린 글 번호: {told}\n글 목록에는 있는데 이미 알린 글 번호에는 없는 글의 번호를 고르세요."}


def ask(text, n=60):
    t = time.time()
    r = llm.create_chat_completion([{"role": "user", "content": text}], temperature=0, max_tokens=n)
    return r["choices"][0]["message"]["content"].strip(), round(time.time() - t, 1)


def three_days(size, seed, how):
    """size: 처음에 이미 알린 글의 수"""
    plan = [1, 1, 1, 1, 0, 0]
    random.Random(seed).shuffle(plan)
    ids = sorted(POSTS)
    start = size + seed * 3
    told, shown, checks = ids[start - size:start], ids[start - size:start], []
    for new in plan:
        shown = shown + ids[start:start + new]
        start += new
        truth = [i for i in shown if i not in told]
        listing = "\n".join(f"{i}. {POSTS[i]}" for i in reversed(shown))
        if how == "프로그램이 비교":
            answer, ans, sec, calls = truth, "", 0, 0
            if truth:
                ans, sec = ask(f"새 글이 올라왔습니다: {POSTS[truth[0]]}\n이 글이 올라왔다고 한 문장으로 알려 주세요.")
                calls = 1
        else:
            ans, sec = ask(ASK.format(posts=listing, rule=RULE[how].format(told=", ".join(map(str, told)))), 300)
            m = re.search(r"\[([^\]]*)\]", ans)
            answer, calls = sorted({int(x) for x in re.findall(r"\d+", m[1])}) if m else [], 1
        checks.append({"truth": truth, "answer": answer, "text": ans, "sec": sec, "calls": calls,
                       "lost": [i for i in truth if i not in answer], "again": [i for i in answer if i not in truth]})
        told = told + truth  # 다음 확인 때는 정답 기록을 줍니다
    return checks


if __name__ == "__main__":
    rows = json.loads(OUT.read_text()) if OUT.exists() else []
    for size in map(int, os.environ.get("SIZES", "10,40").split(",")):
        for how in WAYS:
            for seed in range(int(os.environ.get("SEEDS", 5))):
                if any((r["size"], r["seed"], r["how"]) == (size, seed, how) for r in rows):
                    continue
                rows.append({"size": size, "seed": seed, "how": how, "checks": three_days(size, seed, how)})
                OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
            c = [x for r in rows if (r["size"], r["how"]) == (size, how) for x in r["checks"]]
            print(f"C 글 {size}개 {how}: 확인 {len(c)}번, 정확히 맞음 {sum(not x['lost'] and not x['again'] for x in c)}, 새 글을 놓침 {sum(bool(x['lost']) for x in c)}, "
                  f"알릴 것이 아닌 글을 알림 {sum(bool(x['again']) for x in c)} (모두 {sum(len(x['again']) for x in c)}개), 모델 호출 {sum(x['calls'] for x in c)}번", flush=True)
