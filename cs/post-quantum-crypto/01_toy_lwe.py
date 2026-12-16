"""LWE(오차 있는 학습) 장난감 암호: 오차가 작으면 복호화가 되고, 너무 크면 실패하기 시작합니다. 표준 라이브러리만 사용."""
import random

q = 97          # 모듈러스 (실제 ML-KEM은 3329)
n = 4           # 비밀 벡터 길이 (실제 ML-KEM-768은 3 x 256 = 768)
m = 12          # 공개키에 담을 방정식 개수

def keygen(noise):
    s = [random.randrange(q) for _ in range(n)]                  # 비밀키
    pk = []
    for _ in range(m):
        a = [random.randrange(q) for _ in range(n)]
        e = random.randint(-noise, noise)                        # 작은 오차
        b = (sum(ai * si for ai, si in zip(a, s)) + e) % q
        pk.append((a, b))
    return s, pk

def encrypt(pk, bit):
    rows = [r for r in pk if random.random() < 0.5]              # 방정식 몇 개를 무작위로 골라
    u = [sum(a[i] for a, _ in rows) % q for i in range(n)]       # 왼쪽끼리 더하고
    v = (sum(b for _, b in rows) + bit * (q // 2)) % q           # 오른쪽끼리 더한 뒤 비트를 싣는다
    return u, v

def decrypt(s, u, v):
    d = (v - sum(ui * si for ui, si in zip(u, s))) % q           # 오차의 합 (+ 비트 x 48)
    return 0 if min(d, q - d) < q // 4 else 1                    # 0 근처면 0, 48 근처면 1

for noise in (1, 3, 10):
    random.seed(7)
    ok = 0
    for t in range(1000):
        s, pk = keygen(noise)
        bit = random.randint(0, 1)
        ok += decrypt(s, *encrypt(pk, bit)) == bit
    print(f"오차 최대 ±{noise:>2}: 1000번 중 {ok}번 복호화 성공")
