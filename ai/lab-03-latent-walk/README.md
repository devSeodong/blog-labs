# AI 실험실 ③ 실험: 얼굴 생성 AI의 잠재공간 걷기

원 글: AI 실험실 ③ - AI의 잠재공간에 직접 들어가 보았다 (발행 예정)

공개된 얼굴 생성 모델 StyleGAN2(FFHQ, 1024픽셀)로 얼굴 2,400장을 만들고, 미소·나이·안경에 해당하는 방향을 찾아 처음 보는 얼굴 40장에 더해 봤습니다. 모두 AI가 만든 얼굴이며 실제로 있는 사람이 아닙니다.

![한 방향으로 걸은 결과](walk.png)

| 파일 | 내용 |
| --- | --- |
| `face_model.py` | 공개된 가중치를 읽어 얼굴을 그리는 StyleGAN2 (파이토치) |
| `judges.py` | 미소, 나이, 안경, 같은 사람인지 채점 |
| `01_faces.py` | 얼굴 2,400장 만들기 → `faces.npz` |
| `02_directions.py` | 채점하고 z와 w에서 방향 찾기 → `directions.npz`, `results_directions.json` |
| `03_walk.py` | 걷기, 층 고르기, 안경 성분 빼기, 적은 얼굴로 방향 찾기, 보간 → `results_*.json` |
| `04_demo.py` | 글의 '직접 해 보기'에 쓴 얼굴 96장 만들기 |
| `show.py` | 저장된 결과를 표로 보기 |
| `glasses_judge.npz` | 눈 주변 사진 280장을 직접 보고 표시해 학습한 안경 분류기 |

## 실행

```bash
pip install -r requirements.txt
pip install --no-deps facenet-pytorch torchvision   # 오래된 파이토치를 요구해서 따로 설치합니다
python show.py                        # 저장된 결과를 표로 보기

# 처음부터 다시 하기 (CPU 4코어로 1시간쯤, 메모리 8GB 이상)
# 가중치 두 개를 먼저 내려받습니다.
#  - stylegan2_generator_ffhq.h5 : huggingface.co/matthias-wright/stylegan2 (엔비디아 공식 가중치를 변환한 파일)
#  - 20180402-114759-vggface2.pt : github.com/timesler/facenet-pytorch 의 v2.2.9 릴리스
python 01_faces.py stylegan2_generator_ffhq.h5
python 02_directions.py 20180402-114759-vggface2.pt
python 03_walk.py stylegan2_generator_ffhq.h5 20180402-114759-vggface2.pt
```

## 결과

2026-12-31, 클라우드 CPU 4코어. 시험 얼굴은 웃지 않고 안경이 없으며 채점 AI가 20~40세로 본 40장입니다. 닮은 정도는 얼굴 인식 모델로 잰 값이고, 서로 다른 얼굴끼리는 95%가 0.42보다 낮습니다.

| 방향 (w 공간) | 결과 | 닮은 정도 |
| --- | --- | --- |
| 미소 2걸음 | 40장 중 39장이 웃음 | 0.83 |
| 나이 2걸음 | 평균 +23.0세, 안경이 9장에 생김 | 0.51 |
| 나이 2걸음, 안경 성분을 뺌 | 평균 +22.4세, 안경 0장 | 0.55 |
| 안경 3걸음 | 40장 중 35장이 안경을 씀 | 0.60 |
| 미소 3걸음, 5~8층만 | 40장 모두 웃음, 안경 0장 | 0.81 |

- 비슷한 만큼 바꿨을 때 z 공간은 더 많이 달라졌습니다. 미소 0.68, 나이 0.21, 안경 0.42입니다.
- 방향을 찾은 얼굴 가운데 40세 초과는 39%, 18~28세는 8%가 안경을 썼습니다.
- 얼굴 10장으로 찾은 미소 방향도 20장 중 13~15장을 웃게 했습니다.

## 라이선스

StyleGAN2 가중치는 NVIDIA Source Code License-NC를 따르며 비상업적 용도로만 쓸 수 있습니다. 가중치 파일은 이 저장소에 없습니다.
