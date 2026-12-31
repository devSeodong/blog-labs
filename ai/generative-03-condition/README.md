# 생성형 AI 뚜껑 열기 ③ 실험: '파란 후드티'라는 말은 어떻게 그림이 될까? (조건·샘플링)

원 글: 생성형 AI 뚜껑 열기 ③ (발행 예정)

Stable Diffusion 1.5에 문장, 시드, 설정을 하나씩만 바꿔 넣고 그림이 어떻게 달라지는지 봅니다. 그래픽카드 없이 CPU로 돌렸습니다.

| 파일 | 내용 |
| --- | --- |
| `sd.py`, `color.py` | 문장 인코딩·노이즈 지우기·CFG 계산 함수, 그림에서 색 비율을 재는 함수 |
| `01_words.py` | 시드 × 색 낱말, 문장을 따르는 세기(CFG) 0~30, 한국어 문장, 네거티브 프롬프트 → `results/words.json` |
| `02_steps.py` | 그리는 도중에 red를 blue로 바꾸기, 단계 수 1~50, 샘플러 3종 → `results/steps.json` |
| `03_attention.py` | 그림의 각 칸이 어느 낱말을 봤는지(크로스 어텐션) 모으기 → `results/attention.json` |
| `04_missing.py`, `08_no_window.py` | 문장에 적은 물건이 빠지는지 시드를 바꿔 가며 그리기 → 눈으로 센 결과는 `results/counts.json` |
| `05_tokens.py` | 문장이 토큰으로 나뉘는 모양, 같은 낱말의 숫자 비교 → `results/tokens.json` |
| `06_more_words.py` | 한국어 문장 세 가지, "no cat" 문장 |
| `07_numbers.py` | CFG 계산 예시에 쓴 실제 숫자 → `results/numbers.json` |

## 실행

```bash
pip install torch diffusers transformers pillow numpy
python 01_words.py        # 처음 실행할 때 약 2GB를 내려받습니다. 그림은 out/에 저장됩니다
```

나머지 파일도 같은 방법으로 하나씩 실행하면 됩니다. bfloat16을 빠르게 계산하는 CPU(4코어)에서 20단계 그림 한 장에 25~50초가 걸렸습니다.

## 결과

2026-12-31에 CPU 4코어에서 돌렸습니다.

- **시드 × 색 낱말**: 시드 1~3의 12장 모두 색은 지켜졌습니다. 색만 바꿔도 옷의 크기와 벽의 무늬가 함께 바뀌었습니다.
- **문장을 따르는 세기(CFG)**: 1이면 후드티가 나오지 않았고(시드 1, 2), 2에서 옷 모양이 나타났습니다. 30에서는 색이 뭉개졌습니다.
- **한국어**: "파란 후드티"와 "해 질 녘의 바다"는 시드 1~4에서 한 장도 맞지 않고 한국 사람과 한글을 닮은 글자가 나왔습니다. "나무 의자에 앉은 주황색 고양이"는 네 장 모두 고양이가 나왔습니다.
- **red를 blue로 바꾸기**: 20단계 중 red를 1단계만 쓰면 파란 후드티가, 2단계 이상 쓰면 세 시드 모두 빨강이 남았습니다.
- **단계 수와 샘플러**: DPM-Solver++ 20번과 DDIM 50번이 거의 같은 그림에 도착했습니다. Euler a는 횟수마다 다른 그림이 나왔습니다.
- **네거티브 프롬프트 blue**: 색을 적지 않은 문장에서 네 장 중 두 장이 빨간 옷으로 바뀌었습니다. 문장에 "no cat"이나 "not blue"를 적은 8장에서는 고양이나 파란 옷이 나오지 않았습니다.

| 문장 | 시드 1~20에서 눈으로 센 결과 |
| --- | --- |
| an orange cat sitting on a wooden chair, soft window light | 의자·스툴·벤치가 보임 6장 |
| an orange cat sitting on a wooden chair | 의자·스툴·벤치가 보임 13장 |
| a blue hoodie and a red cap on a table | 파란 후드티와 빨간 모자가 모두 있음 9장 |

그림은 빠른 bfloat16으로 그렸고, 주요 그림 세 장(세기 1, red 2단계 뒤 blue, 파란 후드티 시드 2)은 float32로 다시 그려 같은 그림이 나오는 것을 확인했습니다.

그림 생성은 [stable-diffusion-v1-5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5), 디코더는 [stabilityai/sd-vae-ft-mse](https://huggingface.co/stabilityai/sd-vae-ft-mse)를 썼습니다.
