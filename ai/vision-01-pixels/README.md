# Vision AI 뚜껑 열기 ① 실험: AI에게 고양이는 숫자 405,900개다

원 글: [AI 입문 | Vision AI 뚜껑 열기 ① - AI에게 고양이는 고양이로 보이지 않는다](https://dongseodong.tistory.com/124)

사진 한 장이 컴퓨터 안에서 어떤 숫자 묶음인지, 모델에 들어가기 전에 어떻게 바뀌는지, 사람 눈에는 같은 사진이 숫자로는 얼마나 달라지는지 확인합니다. NumPy와 Pillow만 씁니다.

| 파일 | 내용 |
| --- | --- |
| `01_pixels.py` | 사진의 모양 (300, 451, 3), 눈동자·홍채·코 픽셀의 RGB 값 |
| `02_channels_gray.py` | 채널별 평균, 흑백 변환 공식(0.299R + 0.587G + 0.114B) 직접 계산 |
| `03_to_tensor.py` | 224×224로 줄이고 정규화해 모델 입력 (1, 3, 224, 224)로 만들기 |
| `04_shift_flip_compare.py` | 1픽셀·10픽셀 이동, 좌우 뒤집기, 밝기 +40, 다른 사진과 숫자 차이 비교 |

## 실행

```bash
pip install numpy pillow scikit-image
python prepare_images.py          # chelsea.png(고양이), coffee.png 저장 (scikit-image 예제 사진, CC0)
python 01_pixels.py
python 02_channels_gray.py
python 03_to_tensor.py
python 04_shift_flip_compare.py
```

## 결과

```text
# 01_pixels.py
모양(shape): (300, 451, 3)
숫자 개수: 405900
눈동자 픽셀 (y=112, x=172): [11 11  9]
홍채 픽셀 (y=115, x=150): [144 117  61]
코 픽셀 (y=240, x=265): [128  39   9]

# 04_shift_flip_compare.py
1픽셀 이동: 평균 차이 5.4, 바뀐 숫자 87.5%
10픽셀 이동: 평균 차이 20.2, 바뀐 숫자 97.3%
좌우 뒤집기: 평균 차이 36.2, 바뀐 숫자 98.7%
밝기 +40: 평균 차이 40.0, 바뀐 숫자 100.0%
커피 사진: 평균 차이 62.1, 바뀐 숫자 99.6%
```

사람에게는 1픽셀 옮긴 사진이 똑같은 고양이지만, 숫자로는 87.5%가 바뀝니다. 이 문제를 모델이 어떻게 넘는지가 [②편 CNN](https://dongseodong.tistory.com/129)의 주제입니다.
