# Vision AI 뚜껑 열기 ② 실험: 숫자끼리 빼봤더니 윤곽선이 나타났다 (CNN)

원 글: [AI 입문 | Vision AI 뚜껑 열기 ② - 숫자끼리 빼봤더니 그림의 윤곽선이 나타났다](https://dongseodong.tistory.com/129)

합성곱 필터 하나를 손으로 계산해 보고, 이미 학습된 VGG16이 이동·뒤집기에 얼마나 덜 흔들리는지, 작은 CNN을 직접 학습시키면 정답률이 어떻게 오르는지 확인합니다.

| 파일 | 내용 | 필요 |
| --- | --- | --- |
| `01_sobel_relu_pool.py` | 소벨 필터(세로 윤곽선)를 NumPy로 직접 합성곱 → ReLU → 2×2 최대 풀링 | numpy, pillow |
| `02_vgg16_shift_flip.py` | ImageNet으로 학습된 VGG16에 원본 / 10픽셀 이동 / 좌우 뒤집기를 넣고 예측과 fc2 특징 유사도 비교 | tensorflow |
| `03_mnist_small_cnn.py` | 가중치 5,386개짜리 CNN을 MNIST로 2에폭 학습 | tensorflow |

## 실행

```bash
pip install numpy pillow scikit-image tensorflow
python prepare_images.py          # chelsea.png, coffee.png (scikit-image 예제 사진, CC0)
python 01_sobel_relu_pool.py
python 02_vgg16_shift_flip.py     # 처음 실행 때 VGG16 가중치(약 530MB)를 내려받습니다
python 03_mnist_small_cnn.py
```

## 결과

```text
# 01_sobel_relu_pool.py
입력: (300, 451) → 특징 맵: (298, 449)
눈동자 경계 (y=105, x=164): -249.0
이마 털     (y=60,  x=230): 26.0
ReLU 후 0이 된 칸: 51.1% | 풀링 후: (149, 224)

# 02_vgg16_shift_flip.py
원본: Egyptian_cat 69.3%, 원본과 유사도 1.000
10픽셀 이동: Egyptian_cat 71.8%, 원본과 유사도 0.990
좌우 뒤집기: Egyptian_cat 81.0%, 원본과 유사도 0.958

# 03_mnist_small_cnn.py
학습할 숫자(가중치): 5386
학습 전 정답률: 11.0%
학습 후 정답률: 97.3%
```

[①편](https://dongseodong.tistory.com/124)에서 픽셀 숫자의 97.3%가 바뀌던 10픽셀 이동이, VGG16의 판단 직전 특징으로는 유사도 0.990입니다. MNIST 정답률은 TensorFlow 버전과 하드웨어에 따라 소수점 아래가 조금 달라질 수 있습니다(글의 그림은 97.5%로 다른 실행에서 나온 값입니다).
