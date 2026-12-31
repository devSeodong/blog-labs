"""알림 10개를 보내는 작업자. 정한 자리에서 스스로 강제 종료(SIGKILL)합니다.
python notifier.py <작업 폴더> <서버 주소> <보내고 기록|기록하고 보내기|번호를 붙여 보내기> [꺼질 알림 번호] [꺼질 자리]

꺼질 자리: 시작 전 / 사이 / 끝난 뒤. '사이'는 보내기와 기록 가운데 하나만 끝난 순간입니다.
"""
import json
import os
import signal
import sys
import urllib.request
from pathlib import Path

N = 10
folder, url, how = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
die = (int(sys.argv[4]), sys.argv[5]) if len(sys.argv) > 4 else None
book = folder / "sent.log"
sent = {int(x) for x in book.read_text().split()} if book.exists() else set()


def here(i, where):
    if die == (i, where):
        os.kill(os.getpid(), signal.SIGKILL)


def send(i):
    body = {"text": f"새 글 {i}"}
    if how == "번호를 붙여 보내기":
        body["key"] = f"post-{i}"
    urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode()), timeout=5).read()


def write(i):
    with open(book, "a") as f:
        f.write(f"{i}\n")


for i in range(1, N + 1):
    if i in sent:
        continue
    here(i, "시작 전")
    first, second = (write, send) if how == "기록하고 보내기" else (send, write)
    first(i)
    here(i, "사이")
    second(i)
    here(i, "끝난 뒤")
