"""시뮬레이터: 비밀 x 없이도 검증을 통과하는 기록 (t, c, s)를 만들 수 있다는 것 = 영지식성의 직관."""
import secrets

p, q, g, y = 23, 11, 2, 13   # 공개값만 사용 (x = 7은 모름)

def simulate():
    c = secrets.randbelow(q)
    s = secrets.randbelow(q)
    t = pow(g, s, p) * pow(pow(y, c, p), -1, p) % p   # 커밋을 거꾸로 계산
    return t, c, s

t, c, s = simulate()
assert pow(g, s, p) == t * pow(y, c, p) % p
print("비밀 없이 만든 기록:", (t, c, s))
