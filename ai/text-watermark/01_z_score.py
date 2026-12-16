"""그린/레드 리스트 워터마크(Kirchenbauer 외, 2023)의 z 검정을 손으로 계산해 보기. 표준 라이브러리만 사용."""
import math

def z_score(green, n, gamma=0.5):
    """Kirchenbauer 외(2023)의 z 검정: 그린 토큰이 기대보다 얼마나 많은가"""
    return (green - gamma * n) / math.sqrt(n * gamma * (1 - gamma))

for n, g in [(10, 8), (100, 70), (400, 240), (1000, 600)]:
    z = z_score(g, n)
    p = 0.5 * math.erfc(z / math.sqrt(2))   # 한쪽 p값 (정규근사)
    print(f"n={n:5d}  green={g:4d}  z={z:5.2f}  p={p:.1e}")
