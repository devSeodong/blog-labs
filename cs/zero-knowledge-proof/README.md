# 영지식 증명 예제: 비밀을 숨긴 채 증명하기 (Schnorr)

원 글: [영지식 증명이란? 비밀을 숨긴 채 증명하는 원리 (Schnorr 예제)](https://dongseodong.tistory.com/119)

글에 나온 코드를 그대로 실행할 수 있게 모았습니다. 파이썬 표준 라이브러리만 씁니다. 장난감 크기의 수(p = 23)를 쓰므로 실제 보안은 없습니다.

| 파일 | 내용 |
| --- | --- |
| `01_schnorr_interactive.py` | 슈노르 프로토콜 한 번: 커밋 t → 도전 c → 응답 s → 검증 |
| `02_simulator.py` | 비밀 x 없이 검증을 통과하는 기록 만들기 (영지식성의 직관) |
| `03_hash_is_not_zk.py` | 반례: 값을 해시로만 숨기면 전부 대입해 바로 풀린다 |
| `04_fiat_shamir.py` | 피아트-샤미르 변환으로 비대화형 증명 만들기 |

## 실행

```bash
python 01_schnorr_interactive.py   # t=…, c=…, s=… → 검증 성공 (난수라 매번 다름)
python 02_simulator.py
python 03_hash_is_not_zk.py        # 원래 나이: 27
python 04_fiat_shamir.py
```
