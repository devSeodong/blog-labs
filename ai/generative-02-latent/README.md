# 생성형 AI 뚜껑 열기 ② 실험: AI는 사실 픽셀에 그림을 그리지 않는다? (잠재 공간·VAE)

원 글: 생성형 AI 뚜껑 열기 ② (발행 예정)

사진을 48분의 1 개수의 숫자로 압축했다가 되돌리고, 압축한 숫자를 망가뜨리거나 섞어 봅니다. 고양이 낙서로 작은 오토인코더와 VAE를 학습시키고, 그 숫자 위에서 확산도 해 봅니다.

| 파일 | 내용 |
| --- | --- |
| `prepare_doodles.py`, `prepare_images.py` | Quick, Draw! 낙서 내려받기, 512 × 512 그림 4장 만들기 |
| `doodle_ae.py`, `denoiser.py` | 낙서 오토인코더·VAE·채점 모델, 잠재 숫자의 노이즈를 맞히는 모델 |
| `01_train_doodles.py` | `ae 4`, `ae 16`, `ae 64`, `vae 16`, `vae 32` 학습 |
| `02_doodle_experiments.py` | 숫자 개수별 복원, 무작위 숫자 넣기, 잠재 공간에서 확산 → `results/doodle.json` |
| `03_sd_vae.py` | Stable Diffusion용 VAE로 압축·복원, JPEG 비교, 숫자 망가뜨리기와 섞기 → `results/sd_vae.json` |
| `04_sd_generate.py` | Stable Diffusion 1.5로 그리면서 중간 숫자 꺼내기 → `results/sd_generate.json` |
| `05_speed.py` | 픽셀과 잠재 숫자에서 걸리는 시간 비교 (`../generative-01-diffusion`의 `doodle_model.py` 필요) → `results/speed.json` |

## 실행

```bash
pip install torch numpy diffusers transformers pillow scikit-image
python prepare_doodles.py
for a in "ae 4" "ae 16" "ae 64" "vae 16" "vae 32"; do python 01_train_doodles.py $a; done
python 02_doodle_experiments.py

python prepare_images.py          # 한글 그림에는 Noto Sans KR 또는 애플 산돌고딕 글꼴이 필요합니다
python 03_sd_vae.py               # 처음 실행할 때 VAE 약 335MB를 내려받습니다
python 04_sd_generate.py          # 처음 실행할 때 약 2GB를 내려받습니다
```

## 결과

2026-12-27에 CPU 4코어에서 돌렸습니다. PSNR은 원본과 픽셀이 비슷한 정도이고, 높을수록 비슷합니다.

| 그림 (512 × 512) | 잠재 숫자 16,384개 (1바이트씩) | 16,384바이트 이하 JPEG | 74 × 74로 줄였다가 키움 |
| --- | --- | --- | --- |
| 고양이 | 31.7 | 33.5 | 28.9 |
| 커피 | 30.9 | 31.6 | 25.6 |
| 별 | 28.9 | 30.2 | 24.6 |
| 한글 | 26.9 | 27.6 | 16.8 |

- 숫자 10개를 아무 값으로나 바꿨을 때, 바꾸기 전과의 PSNR: 잠재 숫자 43.6~49.5(10번), JPEG 6.0~11.4(20번)
- 낙서를 되돌렸을 때의 차이(0~255 기준 RMSE): 숫자 64개 37.4, 16개 52.3, 4개 64.5
- 무작위 숫자 16개를 디코더에 넣어 고양이로 판정된 비율: 오토인코더 76%, VAE 83%
- 숫자 64개 위의 확산: 확산 없이 71.5%, 50번 지운 뒤 86.5% (사람 낙서 82.5%)
- 낙서 100장 그리기(다섯 번 재서 가운데 값): 픽셀 모델 6.18초, 잠재 숫자 모델 0.087초. 두 모델은 구조가 다르므로 숫자 개수만의 효과는 아닙니다.
- Stable Diffusion 1.5: 노이즈를 한 번 지우는 데 약 19초, 디코더 9초

낙서는 [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset)(CC BY 4.0), 사진은 scikit-image 예제입니다. VAE는 [stabilityai/sd-vae-ft-mse](https://huggingface.co/stabilityai/sd-vae-ft-mse), 그림 생성은 [stable-diffusion-v1-5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5)를 썼습니다.
