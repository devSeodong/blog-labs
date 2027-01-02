"""밤에 일하는 작업자. 문서 20개를 하나씩 처리합니다.
python worker.py <작업 폴더> <처음부터|이어서>

'AI 호출'은 0.03초 기다리는 함수로 대신했습니다. 호출을 시작할 때마다 calls.log에 한 줄을 남기므로,
작업자가 갑자기 꺼져도 호출이 몇 번 있었는지 셀 수 있습니다.
"""
import json
import os
import sys
import time
from pathlib import Path

N = 20


def call_ai(folder, doc):
    with open(folder / "calls.log", "a") as f:
        f.write(f"{doc}\n")
    time.sleep(0.03)
    return f"문서 {doc} 요약"


def save(folder, state):
    """새 파일에 다 쓴 다음 이름을 바꿉니다. 쓰는 도중에 꺼져도 앞서 저장한 파일은 그대로 남습니다."""
    tmp = folder / "state.tmp"
    tmp.write_text(json.dumps(state, ensure_ascii=False))
    os.replace(tmp, folder / "state.json")


def main(folder, how):
    path = folder / "state.json"
    done = json.loads(path.read_text()) if how == "이어서" and path.exists() else {}
    for doc in range(1, N + 1):
        if str(doc) in done:
            continue
        done[str(doc)] = call_ai(folder, doc)
        if how == "이어서":
            save(folder, done)
    (folder / "report.json").write_text(json.dumps(done, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
