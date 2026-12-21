# Vision AI 뚜껑 열기 ④ 실험: AI는 어떻게 사진과 단어가 같은 의미라는 것을 알까

원 글: [AI 입문 | Vision AI 뚜껑 열기 ④ - AI는 어떻게 사진과 단어가 같은 의미라는 것을 알까?](https://dongseodong.tistory.com/152) (3장, 5장, 7장, 8장, 9장)

OpenAI가 공개한 CLIP(ViT-B/32)을 open_clip으로 돌려 사진과 글의 유사도를 직접 잰 실험과, 원리를 보여 주는 장난감 CLIP입니다. GPU 없이 CPU에서 돌아갑니다.

| 파일 | 내용 |
| --- | --- |
| `experiments.py` | C1 사진 6장 × 설명 6개 유사도(영어·한국어), C2 제로샷 분류와 프롬프트, C3 한계(개수·좌우·글자 붙이기·부정), C4 글로 사진 찾기(15장), C5 PCA와 모달리티 갭 |
| `toy_clip.py` | 사진 6장·설명 6개를 2차원에 놓는 아주 작은 두 인코더를 대조 손실로 학습 (글의 GIF) |

## 준비와 실행

```bash
pip install numpy torch open_clip_torch pillow scikit-image
python experiments.py     # → results.json, fig/ (시험 그림)
python toy_clip.py        # → toy.json
```

사진은 scikit-image에 들어 있는 예제 사진(CC0 등)이고, 개수·좌우 그림은 코드가 그립니다. 처음 실행할 때 CLIP 가중치를 내려받습니다.

## 결과 (2026-12-16, 맥 미니)

| | 결과 |
| --- | --- |
| C1 자기 설명을 가장 가깝다고 고른 사진 | 영어 6/6, 한국어 3/6 |
| C2 고양이 사진, 후보 6개 | cat 92.0%, tiger 6.1% |
| C2 커피 사진, 단어만 / 'a photo of a cup of …' | coffee 94.7% / 77.1% (soup 14.1%) |
| C3 개수 1~5개 (각 10장) | 1개 10, 2개 0, 3개 4, 4개 0, 5개 10 |
| C3 왼쪽 / 오른쪽 (각 20장) | 0 / 20 (40장 모두 '오른쪽') |
| C3 'DOG', 'PIG' 쪽지를 붙인 고양이 | dog 83.7%, pig 98.9% |
| C4 문장 10개로 사진 15장 검색 | 8개 정답이 1위, 나머지 2개는 2위 |
| C5 맞는 짝 / 사진끼리 / 설명끼리 평균 유사도 | 0.28 / 0.51 / 0.77 |
| 장난감 CLIP 손실 | 2.01 → 0.055 (161단계) |

C4의 정답은 글의 그림과 같이 정했습니다(예: "a printed document with text"는 글자 사진과 책 페이지 모두 정답). 실험 중 scikit-image의 흑백 마스크 사진(bool 배열)을 그림으로 바꾸는 한 줄을 고쳤습니다.
