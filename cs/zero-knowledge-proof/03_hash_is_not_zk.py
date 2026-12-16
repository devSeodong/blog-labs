"""반례: 나이를 해시로만 숨기면 가능한 값이 적어 전부 대입해 보면 바로 풀립니다."""
import hashlib

leaked = hashlib.sha256(b"27").hexdigest()   # 서버가 받은 '숨긴' 나이

for age in range(0, 150):                     # 150번만 해 보면 끝
    if hashlib.sha256(str(age).encode()).hexdigest() == leaked:
        print("원래 나이:", age)               # 원래 나이: 27
        break
