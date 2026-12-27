"""광고가 대화와 아무 상관 없이 나올 때, '방금 말한 것'의 광고를 우연히 볼 확률"""
import random

TOPICS = 10      # 하루에 말한 상품·장소·취미의 수
ADS = 100        # 하루에 스쳐 간 광고 수
P = 1 / 5000     # 광고 하나가 특정 화제와 우연히 맞을 확률 (가정)

def day(rng):
    return any(rng.random() < P for _ in range(TOPICS * ADS))

rng = random.Random(0)
N = 4000
one_day = sum(day(rng) for _ in range(N)) / N
one_week = sum(any(day(rng) for _ in range(7)) for _ in range(N)) / N

print(f"계산: 하루 {1 - (1 - P) ** (TOPICS * ADS):.1%}, 일주일 {1 - (1 - P) ** (TOPICS * ADS * 7):.1%}")
print(f"모의실험 {N:,}번: 하루 {one_day:.1%}, 일주일 {one_week:.1%}")
