"""세 생성기의 1,000,000바이트에 간단한 통계 검사. 통과해도 예측 불가능하다는 뜻은 아닙니다."""
import os, random
from collections import Counter
N = 1_000_000
A, C, M = 0x5DEECE66D, 0xB, (1 << 48) - 1
def java(n):
    s, out = (20261226 ^ A) & M, bytearray()
    while len(out) < n:
        s = (s * A + C) & M; out += (s >> 16).to_bytes(4, "big")
    return bytes(out[:n])
def report(name, b):
    ones = sum(x.bit_count() for x in b) / (8 * N)
    c = Counter(b); e = N / 256
    chi = sum((c[i] - e) ** 2 / e for i in range(256))
    same = sum(x == y for x, y in zip(b, b[1:])) / (N - 1)
    print(f"{name:22} 1의 비율 {ones*100:.3f}%  카이제곱 {chi:6.1f}  이웃이 같은 비율 {same*100:.3f}%")
print("기대값: 1의 비율 50%, 카이제곱 약 255 (99% 구간 약 199~317), 이웃이 같은 비율 0.391%")
report("java.util.Random 방식", java(N))
report("메르센 트위스터", random.Random(20261226).randbytes(N))
report("os.urandom (CSPRNG)", os.urandom(N))
