"""두 프로그램이 글자나 소리를 보내지 않고 '기다린 시간'만으로 음을 전하는 실험입니다.

보내는 쪽은 공용 자물쇠를 음마다 정해 둔 시간만큼 잡고 있습니다.
받는 쪽은 자물쇠가 풀릴 때까지 자신이 기다린 시간을 재서 어떤 음인지 맞힙니다.
OpenAI의 에이전트가 쓴 코드가 아니라 원리를 보려고 직접 만든 예시입니다.
"""
import json
import multiprocessing as mp
import random
import statistics
import sys
import time

NOTES = "도레미파솔라시"
SONG = "도도솔솔라라솔파파미미레레도"      # 반짝반짝 작은 별
BASE = 0.005                               # 음과 상관없이 늘 기다리는 시간(초)
TUNE = 10                                  # 기준 시간을 맞추는 데 쓰는 음의 수


def sender(lock, ready, start, got, song, step):
    for note in song:
        lock.acquire()
        ready.set()                        # "자물쇠를 잡았습니다" 신호
        start.wait(); start.clear()
        time.sleep(BASE + NOTES.index(note) * step)
        lock.release()
        got.wait(); got.clear()            # 받는 쪽이 다 잴 때까지 다음 음을 시작하지 않습니다


def listen(song, step):
    """받는 쪽. 음 이름은 한 번도 전달받지 않고 기다린 시간만 잽니다."""
    lock = mp.Lock()
    ready, start, got = mp.Event(), mp.Event(), mp.Event()
    song = "도" * TUNE + song              # 먼저 '도'만 보내 서로 기준 시간을 맞춥니다
    p = mp.Process(target=sender, args=(lock, ready, start, got, song, step))
    p.start()
    waits = []
    for _ in song:
        ready.wait(); ready.clear()
        t = time.perf_counter()
        start.set()
        with lock:
            waited = time.perf_counter() - t
        got.set()
        waits.append(waited)
    p.join()
    base = statistics.median(waits[:TUNE])
    waits = waits[TUNE:]
    heard = "".join(NOTES[min(max(round((w - base) / step), 0), 6)] for w in waits)
    return heard, [w * 1000 for w in waits]


if __name__ == "__main__":
    heard, waits = listen(SONG, 0.010)
    print("보낸 음  ", SONG)
    print("알아낸 음", heard)
    print("기다린 시간(ms)", " ".join(f"{w:.1f}" for w in waits[:7]), "...")

    random.seed(7)
    song = "".join(random.choice(NOTES) for _ in range(300))
    print("\n음 사이 간격 / 맞힌 음 (무작위 음 300개)")
    rows = []
    for ms in (10, 1, 0.1, 0.03, 0.01):
        heard, w = listen(song, ms / 1000)
        ok = sum(a == b for a, b in zip(song, heard))
        rows.append(dict(step_ms=ms, correct=ok, total=len(song)))
        print(f"{ms:>5} ms   {ok}개 ({ok / len(song):.1%})")
    if "--save" in sys.argv:
        json.dump(dict(python=sys.version.split()[0], song=SONG, first_waits_ms=[round(x, 2) for x in waits], rows=rows),
                  open("results.json", "w"), ensure_ascii=False, indent=1)
