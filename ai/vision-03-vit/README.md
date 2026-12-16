# Vision AI 뚜껑 열기 ③ 실험: 그림도 문장처럼 토큰으로 쪼갤 수 있을까 (ViT)

원 글: [AI 입문 | Vision AI 뚜껑 열기 ③ - 그림도 문장처럼 토큰으로 쪼갤 수 있을까?](https://dongseodong.tistory.com/133)

구글이 공개한 ViT-B/16 가중치를 프레임워크 없이 **NumPy로 직접 계산**하는 최소 구현(`vit.py`, 50줄 남짓)을 만들어, 사진이 조각 → 토큰 → 어텐션을 거쳐 판단이 되는 과정을 확인합니다.

| 파일 | 내용 |
| --- | --- |
| `vit.py` | ViT-B/16 순전파 (패치 임베딩, [CLS], 위치 임베딩, 셀프 어텐션 12층, 분류) |
| `01_patches_to_tokens.py` | 224×224 사진 → 16×16 조각 196개 → 토큰 (197, 768) → 예측 |
| `02_attention_eye.py` | 고양이 왼쪽 눈 조각이 1층과 12층에서 어느 조각을 가장 많이 보는지 |
| `03_shuffle_and_position.py` | 조각 순서 섞기, 위치 임베딩 빼기 |

## 실행

```bash
pip install numpy pillow scipy scikit-image
python download_weights.py        # ViT-B_16-224.npz (약 346MB) + imagenet_class_index.json
python prepare_images.py          # chelsea.png, coffee.png (scikit-image 예제 사진, CC0)
python 01_patches_to_tokens.py
python 02_attention_eye.py
python 03_shuffle_and_position.py
```

가중치는 [google-research/vision_transformer](https://github.com/google-research/vision_transformer)가 공개한 ImageNet-21k 사전학습 + ImageNet-1k 미세조정 모델입니다. 다른 곳에 받아 두었다면 `VIT_NPZ` 환경 변수로 경로를 지정할 수 있습니다.

## 결과

```text
# 01_patches_to_tokens.py
사진: (224, 224, 3) = 150528 개 숫자
조각: (196, 768) ← 조각 196개, 조각마다 16x16x3 = 768개 숫자
토큰: (196, 768)
트랜스포머 입력: (197, 768)
판단: [('Egyptian_cat', 97.7), ('tiger_cat', 0.9), ('tabby', 0.8)]

# 02_attention_eye.py
1층: 눈 조각이 가장 많이 보는 조각 [(5, 5), (5, 6), (6, 6)] | 평균 거리 43픽셀
12층: 눈 조각이 가장 많이 보는 조각 [(4, 13), (10, 11), (3, 12)] | 평균 거리 103픽셀

# 03_shuffle_and_position.py
원본               고양이 계열  99.4% | 1등 ('Egyptian_cat', 97.5)
조각 순서 섞기         고양이 계열   0.2% | 1등 ('ant', 18.5)
위치 임베딩 빼기        고양이 계열   0.1% | 1등 ('barn_spider', 17.1)
위치 임베딩 빼고 조각 섞기  고양이 계열   0.1% | 1등 ('barn_spider', 17.1)
```

위치 임베딩을 빼면 조각을 섞든 안 섞든 결과가 똑같습니다. 어텐션은 순서를 모르고, 순서 정보는 전부 위치 임베딩이 들고 있다는 뜻입니다.
