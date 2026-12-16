"""슈노르(Schnorr) 프로토콜 한 번 돌려 보기: 비밀 x를 보여 주지 않고 'y = g^x mod p의 x를 안다'를 증명합니다.
장난감 크기의 수(p=23)라 실제 보안은 없습니다."""
import secrets

p, q, g = 23, 11, 2          # 공개 파라미터 (실제로는 2048비트 이상이나 타원곡선 사용)

# 증명자
x = 7                        # 비밀
y = pow(g, x, p)             # 공개값 13

r = secrets.randbelow(q)     # 매 증명마다 새 난수! (예제에서는 3)
t = pow(g, r, p)             # 커밋 → 검증자에게 전송

# 검증자
c = secrets.randbelow(q)     # t를 받은 뒤에 도전값 결정 (예제에서는 4)

# 증명자
s = (r + c * x) % q          # 응답 → 검증자에게 전송

# 검증자
assert pow(g, s, p) == (t * pow(y, c, p)) % p
print(f"t={t}, c={c}, s={s} → 검증 성공")
