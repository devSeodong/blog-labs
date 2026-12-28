# AI 실험실 ② 실험: PDF 읽는 방식 벤치마크

원 글: [AI 실험실 ② - 같은 LLM인데 PDF 읽는 방식을 바꿨더니 정확도가 달라졌다](https://dongseodong.tistory.com/181)

같은 LLM에게 같은 PDF와 같은 질문을 주고, PDF를 읽어서 넘겨주는 방법만 바꿔 정답 수를 비교했습니다. 문서는 가상의 사업 현황 10개를 여섯 가지 모양으로 저장한 PDF 60개이고, 문제는 480개입니다.

| 파일 | 내용 |
| --- | --- |
| `make_pdfs.py` | 시험용 PDF와 문제 만들기 → `pdf/`, `questions.json` |
| `read_pdfs.py` | 네 가지 방법으로 글 뽑기 → `contexts.json`, 온전히 남은 숫자 수 → `kept.json` |
| `bench.py` | 읽는 방법마다 같은 질문하기 → `results.json` |
| `score.py` | `results.json`을 채점해 표로 보기 |
| `break_test.py` | 줄이 바뀌는 자리만 옮긴 확인 실험 → `break_results.json` |
| `word_test.py` | '선정'을 '합격'으로 바꾸기, 해상도, 질문 문구 확인 실험 → `word_results.json` |

## 실행

```bash
pip install -r requirements.txt
python score.py                       # 저장된 답을 채점해 보기

# LLM에게 처음부터 다시 물어보기 (3,120번)
ollama pull qwen3-vl:4b-instruct
rm results.json
python bench.py
python break_test.py
python word_test.py

# PDF와 글도 다시 만들기 (tesseract와 한국어 데이터 필요)
python make_pdfs.py NotoSansKR.ttf
python read_pdfs.py
```

## 결과

2026-12-27, Qwen3-VL 4B(Ollama, temperature 0), 맥 미니. pypdf 6.21, pdfplumber 0.11, PyMuPDF4LLM 2.3, Tesseract 5.3.4.

적힌 값을 찾는 문제 70개 중 맞힌 개수입니다.

| 방법 | 이름 | 선 있는 표 | 선 없는 표 | 빈칸 있는 표 | 칸을 합친 표 | 두 단 글 | 스캔한 표 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 글자만 (pypdf) | `text` | 69 | 69 | 43 | 64 | 61 | 0 |
| 간격 맞춤 (pdfplumber) | `layout` | 69 | 69 | 58 | 68 | 69 | 0 |
| 마크다운 (PyMuPDF4LLM) | `md` | 70 | 70 | 64 | 67 | 64 | 0 |
| OCR (Tesseract, 선 지움) | `ocr` | 69 | 69 | 55 | 66 | 62 | 67 |
| 사진 (150dpi) | `photo` | 69 | 69 | 64 | 68 | 53 | 69 |
| 마크다운 + 사진 | `both` | 70 | 70 | 69 | 68 | 70 | 69 |
| 정답으로 만든 표 | `answer` | 70 | - | 69 | 69 | - | - |

- 가장 큰 값을 고르는 문제는 따로 셌습니다. 정답으로 만든 표를 줘도 30개 중 18개였습니다.
- 답이 '빈칸'인 문제 20개: 글자만 0, 간격 맞춤 11, OCR 13, 마크다운 17, 사진 17, 마크다운 + 사진 19, 정답 표 19.
- 두 단 글을 사진으로 주고 '선정' 값을 물으면 100번 중 0번 맞혔고, 틀린 답은 모두 '신청' 값이었습니다. 줄 자리를 옮기면 1번, 250dpi로 찍으면 0번, 질문을 자세히 쓰면 3번, '선정'을 '합격'으로 바꾸면 95번 맞혔습니다.

## 읽을 때 주의

- 작은 모델 하나와 한 쪽짜리 가상 문서의 결과입니다. 문서 모양마다 70문제라서 한두 개 차이는 의미를 두기 어렵습니다.
- 250dpi 사진은 토큰이 크기만큼 늘지 않았습니다. 모델에 들어가기 전에 줄어들었을 수 있습니다.
- 채점은 마지막 숫자 또는 사업(부서) 이름이 정답과 정확히 같은지만 봅니다. 글자를 잘못 옮긴 이름도 오답입니다.

글꼴은 [Noto Sans KR](https://fonts.google.com/noto/specimen/Noto+Sans+KR)(SIL Open Font License)을 썼습니다.
