# AI 텍스트 워터마크 실험: textGrain으로 본 원리와 한계

원 글: [AI 텍스트 워터마크 - textGrain으로 본 원리와 한계 (2026)](https://dongseodong.tistory.com/128)

OpenAI가 공개한 텍스트 워터마크 참조 구현 [textGrain](https://github.com/openai/textgrain)을 직접 실행하고, 장난감 확률분포에서 어떤 조건일 때 워터마크가 잡히고 어떤 조건에서 사라지는지 측정했습니다. 실제 LLM이 아니라 토큰 24개짜리 확률분포로 원리만 확인한 실험입니다.

| 파일 | 내용 |
| --- | --- |
| `01_z_score.py` | 그린/레드 리스트 방식(Kirchenbauer 외, 2023)의 z 검정을 손으로 계산 |
| `02_toy_embed_detect.py` | textGrain으로 워터마크를 넣고(beta 0.36) 빼고(beta 0) 검출 |
| `03_detection_rate.py` | 길이, 엔트로피, 무작위 편집, 다른 키, 오탐을 조건별 200번씩 측정 → `results.json` |
| `04_human_with_key.py` | 키를 아는 사람이 모델 없이 후보 4개 중 골라 쓰면 워터마크가 생길까 |

## 준비와 실행

```bash
git clone https://github.com/openai/textgrain.git   # 이 폴더 안에 받기 (Apache 2.0)
pip install "blake3>=1.0,<2"
python 01_z_score.py
python 02_toy_embed_detect.py
python 03_detection_rate.py    # CPU 코어를 모두 써서 수 분
python 04_human_with_key.py
```

textgrain.py를 다른 곳에 받아 두었다면 `TEXTGRAIN=/경로/textgrain.py`로 지정할 수 있습니다. 예제 키 `bytes(range(32))`는 저장소 데모와 같은 공개 예제 키입니다.

## 결과

| 조건 | 검출률 |
| --- | --- |
| 고른 분포(엔트로피 4.39비트), 길이 5 / 10 / 15 / 20 / 40토큰 | 19 / 80 / 98 / 100 / 100% |
| 160토큰에서 토큰을 무작위로 10 / 25 / 50% 바꿈 | 100 / 98 / 22% |
| 답이 거의 정해진 분포(0.23비트), 길이 40 / 160 / 640토큰 | 4 / 5 / 13% |
| 다른 키로 검출 | 0% |
| 워터마크 없는 글을 워터마크로 오판 (유의수준 1%) | 0.6% |

키를 아는 사람이 후보 4개 중 점수가 높은 토큰을 고르기만 해도, 20토큰에서 p = 9.5e-5로 검출됐습니다. 워터마크는 'AI가 썼다'가 아니라 '이 키로 고른 흔적이 있다'를 보여 준다는 뜻입니다.
