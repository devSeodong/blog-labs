"""파이썬 random(메르센 트위스터)의 출력 624개로 내부 상태를 복원해 다음 값을 맞힙니다."""
import random, secrets, time

def undo_right(y, s):
    x = y
    for _ in range(32 // s + 1): x = y ^ (x >> s)
    return x
def undo_left(y, s, mask):
    x = y
    for _ in range(32 // s + 1): x = y ^ ((x << s) & mask)
    return x & 0xFFFFFFFF
def untemper(y):
    y = undo_right(y, 18); y = undo_left(y, 15, 0xEFC60000)
    y = undo_left(y, 7, 0x9D2C5680); return undo_right(y, 11)

target = random.Random(secrets.randbits(256))      # 256비트짜리 진짜 무작위 씨앗
seen = [target.getrandbits(32) for _ in range(624)]
t = time.perf_counter()
clone = random.Random()
clone.setstate((3, tuple(untemper(v) for v in seen) + (624,), None))
ms = (time.perf_counter() - t) * 1000
hit = sum(clone.getrandbits(32) == target.getrandbits(32) for _ in range(100_000))
print(f"관찰한 출력 624개, 복원 {ms:.1f} ms")
print(f"다음 100,000개 중 맞힌 개수: {hit:,}")
