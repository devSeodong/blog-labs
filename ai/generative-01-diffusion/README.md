# 생성형 AI 뚜껑 열기 ① 실험: AI는 그림을 그리기 위해 먼저 그림을 망가뜨린다 (확산 모델)

원 글: [생성형 AI 뚜껑 열기 ① - AI는 그림을 그리기 위해 먼저 그림을 망가뜨린다](https://dongseodong.tistory.com/175)

노이즈를 맞히도록만 학습한 모델이 어떻게 그림을 만드는지 확인합니다. 고양이 낙서로 작은 확산 모델을 처음부터 학습시키고, 구글이 공개한 고양이 사진 모델도 돌립니다.

| 파일 | 내용 |
| --- | --- |
| `prepare_doodles.py` | Quick, Draw! 낙서 내려받기 (고양이 전체, 채점용 9종은 1만 장씩) |
| `doodle_model.py` | 노이즈 섞기, U-Net, 노이즈에서 그림 만들기 |
| `01_train_doodles.py` | 고양이 낙서 10만 장으로 학습 → `doodle.pt` |
| `03_doodle_experiments.py` | 단계 수, 한 번에 지우기와 평균, 집을 고양이로, 닮은 학습 그림 찾기 → `results/doodle_results.json` |
| `prepare_images.py` | 실제 고양이 사진 (scikit-image 예제, CC0) |
| `02_real_cat.py` | `google/ddpm-ema-cat-256`으로 고양이 사진 만들기, 사진을 망가뜨렸다가 되돌리기 → `out/real.json` (제가 돌린 결과는 `results/real.json`) |

## 실행

```bash
pip install torch numpy
python prepare_doodles.py
python 01_train_doodles.py          # CPU 4코어에서 약 25분
python 03_doodle_experiments.py

pip install diffusers transformers pillow scikit-image
python prepare_images.py
python 02_real_cat.py chelsea.png out
```

## 결과

낙서 모델은 CPU 4코어에서, 고양이 사진 모델은 맥 미니(MPS)에서 2026-12-26에 돌렸습니다. 단계 번호는 0부터 999까지입니다.

| 나눠 지운 횟수 | 1 | 3 | 5 | 10 | 20 | 50 | 100 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 고양이로 판정 (200장) | 21% | 62% | 85% | 83.5% | 84.5% | 84.5% | 84% |

사람이 그린 고양이 낙서는 82.7%가 고양이로 판정됩니다.

| 집 그림을 망가뜨린 단계 | 원본 | 200 | 400 | 600 | 800 | 999 |
| --- | --- | --- | --- | --- | --- | --- |
| 되돌린 뒤 고양이로 판정 | 0.5% | 0.5% | 50% | 82.5% | 82.5% | 81% |

- 모델이 예상한 완성 그림은 694단계 무렵 낙서 10만 장의 평균과 가장 닮았고(상관계수 0.90), 끝에서는 0.53까지 내려갑니다. 사람의 낙서 한 장과 평균의 상관계수는 0.50입니다.
- 가장 가까운 학습 그림까지의 거리(중간값): 모델 그림 16.9, 학습에 쓰지 않은 사람 낙서 16.5
- 고양이 사진은 500~600단계까지 망가뜨려도 같은 구도로 돌아오고, 700단계부터 달라졌습니다.

그림을 만들 때는 노이즈를 새로 섞지 않는 DDIM 방식을 썼고, 망가뜨린 그림을 되돌리는 실험과 사진 12장 만들기는 단계마다 노이즈를 새로 섞는 방식을 썼습니다.

낙서 자료는 [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset)(CC BY 4.0)입니다. 고양이 판정은 이 폴더에서 학습시킨 작은 분류 모델이 한 것이라, 방법끼리 비교하는 용도로만 봐야 합니다.
