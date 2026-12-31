# Vision AI 뚜껑 열기 ⑦ 실험: 글자는 다 읽었는데 표를 모르는 이유

원 글: [Vision AI 뚜껑 열기 ⑦ - AI는 글자를 다 읽었는데 왜 표를 이해하지 못할까?](@@URL@@)

같은 표를 글자, 글자와 자리, 복원한 표, 사진으로 바꿔 같은 모델에게 주고 같은 문제를 냈습니다.

| 파일 | 내용 |
| --- | --- |
| `make_tables.py` | 시간표 20장과 재고표 5개, 문제 만들기 → `pdf/`, `docs.json` |
| `read_tables.py` | OCR로 읽고, 선을 보고 칸을 되찾아 글로 적기 → `contexts.json` |
| `experiments.py` | 방법마다 같은 문제 내기 → `results.json` |
| `show.py` | 실행 화면 다시 보기 (`읽기`, `질문`) |

## 실행

```bash
pip install -r requirements.txt
ollama pull qwen3-vl:4b-instruct
rm results.json
python experiments.py                  # 저장된 PDF와 글로 문제만 다시 내기

# PDF와 글도 다시 만들기 (tesseract와 한국어 데이터 필요)
python make_tables.py NotoSansKR-Regular.ttf NotoSansKR-Bold.ttf
python read_tables.py
```

## 결과

2027-01-01, Qwen3-VL 4B(Ollama 0.40.21, temperature 0), 맥 미니. OCR은 Tesseract 5.3.4.

빈칸과 합친 칸이 있는 시간표 10장, 80문제입니다.

| 방법 | 이름 | 한 칸 | 빈칸 | 합친 칸 | 합계 | 읽은 토큰(평균) |
| --- | --- | --- | --- | --- | --- | --- |
| PDF에서 뽑은 글자 | `text` | 13/30 | 2/20 | 1/30 | 16 | 191 |
| OCR로 읽은 글자 | `ocr` | 7/30 | 2/20 | 3/30 | 12 | 174 |
| OCR 글자 + 자리 숫자 | `boxes` | 8/30 | 7/20 | 5/30 | 20 | 973 |
| HTML 표 | `html` | 21/30 | 13/20 | 14/30 | 48 | 419 |
| 칸을 펼친 표 | `filled` | 22/30 | 17/20 | 25/30 | 64 | 282 |
| 사진 보고 바로 답하기 | `photo` | 10/30 | 5/20 | 10/30 | 25 | 1,117 |
| 사진을 옮겨 적은 뒤 답하기 | `copy` | 27/30 | 17/20 | 19/30 | 63 | 254 (옮겨 적는 데 쓴 토큰 제외) |

- 꽉 찬 시간표 10장(80문제): OCR 글자 30, 펼친 표 55, 사진 35.
- 재고표 5개(50문제): 200글자마다 자른 조각 6, 머리글을 붙인 조각 50, 자르지 않은 표 49.
- 모델이 사진을 보고 옮겨 적은 표는 350칸 중 317칸이 맞았습니다.

## 읽을 때 주의

- 작은 모델 하나와 가상 표의 결과입니다. 큰 모델에서는 다를 수 있습니다.
- 수업 이름이 정답과 정확히 같을 때만 맞은 것으로 셌습니다. OCR이 '합창'을 '합장'으로 읽어 틀린 답도 오답입니다.
- 칸 찾기 코드는 선이 뚜렷하고 기울지 않은 표에서만 동작합니다.

글꼴은 [Noto Sans KR](https://fonts.google.com/noto/specimen/Noto+Sans+KR)(SIL Open Font License)을 썼습니다.
