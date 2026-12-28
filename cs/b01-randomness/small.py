"""작은 선형 합동 생성기와, 같은 r을 두 번 쓴 서명에서 비밀 x 구하기."""
s, seq = 7, []
for _ in range(17): seq.append(s); s = (5 * s + 3) % 16
print("seed 7:", seq)
q, x, r = 11, 7, 3
c1, c2 = 4, 6
s1, s2 = (r + c1 * x) % q, (r + c2 * x) % q
print("s1, s2 =", s1, s2, " x =", (s1 - s2) * pow(c1 - c2, -1, q) % q)
import math
for n, k in (("동전 1번", 2), ("6자리 번호", 10**6), ("PID", 32768), ("하루의 밀리초", 86_400_000), ("java 씨앗", 2**48), ("128비트 키", 2**128)):
    print(n, f"{math.log2(k):.1f}비트")
