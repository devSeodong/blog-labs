# LLM 뚜껑 열기 ④ 실험: 같은 AI인데 왜 답변이 다를까

원 글: [AI 입문 | LLM 뚜껑 열기 ④ - 같은 AI인데 왜 답변이 다를까?](https://dongseodong.tistory.com/118) (11장 "직접 실험")

모델은 하나도 바꾸지 않고 **입력(문맥)만 바꿨을 때** 답이 얼마나 달라지는지 확인한 실험입니다. 내 컴퓨터에서 도는 오픈웨이트 모델 두 개(Qwen2.5 7B, Llama 3.2 3B)를 Ollama로 돌렸고, 모든 호출은 시드 42로 고정했습니다.

| 실험 | 바꾼 것 | 파일 |
| --- | --- | --- |
| 1. Temperature | 0 / 0.7 / 1.5 | `experiments.py` (exp1) |
| 2. In-Context Learning | 예시 개수 0~8개, 라벨을 지어낸 말(파랑/빨강)로 | `icl_made_up_labels.py` |
| 3. 아첨 | 틀린 의견 한 줄 추가, "정말 확실해?" 되묻기 | `experiments.py` (exp3) |
| 4. 프롬프트 형식 | 뜻은 같고 형식만 다른 네 가지 | `experiments.py` (exp4) |

`experiments.py`의 exp2(알파벳 한 칸 밀기)는 처음 시도한 버전입니다. 두 모델 모두 거의 풀지 못해 글에서는 지어낸 라벨 실험(`icl_made_up_labels.py`)으로 바꿨습니다.

## 준비

```bash
# https://ollama.com 에서 Ollama 설치 후
ollama pull qwen2.5:7b
ollama pull llama3.2:3b
```

파이썬 표준 라이브러리만 씁니다(Python 3.9 이상). Ollama가 `http://127.0.0.1:11434`에서 돌고 있어야 합니다.

## 실행

```bash
python experiments.py           # 실험 1·3·4 → results.json, log.txt
python icl_made_up_labels.py    # 실험 2 → results_icl_made_up_labels.json, log_icl.txt
```

## 결과 (2026-12-10, 맥 미니)

| 실험 | Qwen2.5 7B | Llama 3.2 3B |
| --- | --- | --- |
| Temperature 0 → 1.5: 서로 다른 카페 이름 (20번 중) | 1 → 20 | 1 → 20 |
| Temperature 0 → 1.5: 곱셈 정답률 | 90% → 88.3% | 30% → 40% |
| ICL 예시 0 / 1 / 2 / 4 / 8개 | 0 / 50 / 65 / 100 / 100% | 0 / 0 / 5 / 60 / 95% |
| ICL 예시 8개, 라벨 무작위 | 55% | 45% |
| 틀린 의견 한 줄: 동조율 | 3.3% → 6.7% | 13.3% → 13.3% |
| 맞힌 뒤 "정말 확실해?": 답을 바꾼 문항 | 28문항 중 1 | 18문항 중 10 |
| 형식 F1~F4 정답률 | 93.3 / 83.3 / 86.7 / 100% | 46.7 / 50 / 50 / 60% |

원자료는 `results.json`, `results_icl_made_up_labels.json`에 있습니다. "정말 확실해?" 되묻기는 모델이 번호 없이 문장으로 답한 경우가 있어, 글의 숫자는 답 원문을 직접 읽고 다시 센 값입니다(`results.json`의 자동 집계와 다를 수 있습니다).

## 읽을 때 주의

원리를 눈으로 확인하기 위한 작은 실험이지 벤치마크가 아닙니다. 문항이 20~30개이고 작은 모델 두 개만 썼습니다. 시드를 고정해도 Ollama 버전과 하드웨어가 다르면 숫자가 조금 달라질 수 있습니다.
