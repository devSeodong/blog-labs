# 양자내성암호 예제: 격자 암호(LWE)와 ML-KEM 직접 돌려 보기

원 글: [양자내성암호(PQC)란? 격자 암호 원리와 NIST 전환 일정 (ML-KEM, LWE)](https://dongseodong.tistory.com/123)

| 파일 | 내용 | 필요 |
| --- | --- | --- |
| `01_toy_lwe.py` | LWE 장난감 암호: 오차가 작으면 복호화 성공, 크면 실패하기 시작 | 표준 라이브러리 |
| `02_mlkem_mldsa.py` | ML-KEM-768 캡슐화 / 역캡슐화, ML-DSA-65 서명, X25519와 크기 비교 | `pip install "cryptography>=48"` |
| `MlKemExample.java` | JDK의 ML-KEM API (JEP 496) | JDK 24 이상 |
| `check_my_env.sh` | 내 OpenSSL·OpenSSH가 ML-KEM을 지원하는지, 서버가 X25519MLKEM768을 지원하는지 확인 | openssl, ssh |

## 실행과 결과

```bash
python 01_toy_lwe.py
# 오차 최대 ± 1: 1000번 중 1000번 복호화 성공
# 오차 최대 ± 3: 1000번 중 1000번 복호화 성공
# 오차 최대 ±10: 1000번 중 872번 복호화 성공

pip install "cryptography>=48"
python 02_mlkem_mldsa.py
# 공개키 크기   : 1184 바이트
# 암호문 크기   : 1088 바이트
# 공유 비밀 크기: 32 바이트
# 두 비밀이 같은가? True
# X25519 공개키 : 32 바이트
# ML-DSA-65 공개키: 1952 바이트, 서명: 3309 바이트

java MlKemExample.java
# 암호문 크기: 1088 바이트
# 두 비밀이 같은가? true
```

`MlKemExample.java`는 글에 실은 JEP 496 예제 코드를 `main`으로 감싸고 결과 출력 두 줄을 더한 것입니다.
