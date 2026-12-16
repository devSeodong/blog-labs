"""ML-KEM-768 키 캡슐화와 ML-DSA-65 서명을 파이썬 cryptography 패키지로 실제로 돌려 보기.
필요: pip install "cryptography>=48" """
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

# 1) 받는 사람: ML-KEM-768 키 쌍 만들기
dk = MLKEM768PrivateKey.generate()          # 개인키(보관)
ek = dk.public_key()                         # 공개키(상대에게 보냄)

# 2) 보내는 사람: 공개키로 "캡슐화" → 공유 비밀 + 암호문
shared_a, ciphertext = ek.encapsulate()

# 3) 받는 사람: 개인키로 "역캡슐화" → 같은 공유 비밀
shared_b = dk.decapsulate(ciphertext)

print("공개키 크기   :", len(ek.public_bytes_raw()), "바이트")
print("암호문 크기   :", len(ciphertext), "바이트")
print("공유 비밀 크기:", len(shared_a), "바이트")
print("두 비밀이 같은가?", shared_a == shared_b)

# 비교: 지금 TLS가 쓰는 X25519 공개키
x = X25519PrivateKey.generate().public_key().public_bytes_raw()
print("X25519 공개키 :", len(x), "바이트")

# 전자서명 ML-DSA-65
sk = MLDSA65PrivateKey.generate()
sig = sk.sign(b"hello pqc")
sk.public_key().verify(sig, b"hello pqc")   # 틀리면 예외
print("ML-DSA-65 공개키:", len(sk.public_key().public_bytes_raw()), "바이트, 서명:", len(sig), "바이트")
