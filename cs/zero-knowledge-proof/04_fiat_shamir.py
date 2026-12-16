"""피아트-샤미르 변환: 도전값 c를 해시로 만들어, 검증자와 주고받지 않는 비대화형 증명으로 바꾸기."""
import hashlib, secrets

p, q, g = 23, 11, 2
x = 7
y = pow(g, x, p)

def challenge(*vals):
    # 공개 파라미터, 공개키, 커밋을 '전부' 해시에 넣어야 안전합니다
    h = hashlib.sha256("|".join(map(str, vals)).encode()).digest()
    return int.from_bytes(h, "big") % q

# 증명자: 혼자서 증명 (t, s) 생성
r = secrets.randbelow(q)
t = pow(g, r, p)
c = challenge(p, q, g, y, t)
s = (r + c * x) % q
proof = (t, s)

# 검증자: 나중에, 누구든
t, s = proof
c = challenge(p, q, g, y, t)
assert pow(g, s, p) == t * pow(y, c, p) % p
print("비대화형 증명 검증 성공:", proof)
