# 엿듣지 않고 다음에 살 물건 맞히기

원 글: [말만 했는데 광고가 뜨는 이유 - 스마트폰은 정말 듣고 있을까?](https://dongseodong.tistory.com/169)

말만 했는데 광고가 뜨는 일이 마이크 없이도 가능한지 확인했습니다. 글에서 용의자로 꼽은 다섯 가운데 "내 손가락", "나를 닮은 남들", "우연"을 직접 돌려 봤습니다.

## 무엇을 실험했나

| 파일 | 내용 |
| --- | --- |
| `recommend.py` | 산 물건이 많이 겹치는 고객 50명만 보고, 한 번도 산 적 없는 물건 10개를 추천합니다. |
| `quiz.py` | 네 상품 중 고객이 다음에 처음 산 것을 고르는 문제를 만들어 채점합니다. 글에 있는 "사람 대 AI" 게임의 바탕입니다. |
| `pixel_lab.py` | 서로 다른 사이트 두 곳에 같은 광고 서버의 1픽셀 그림을 넣고, 서버에 남는 기록을 봅니다. |
| `coincidence.py` | 광고가 대화와 아무 관계가 없을 때 우연히 겹칠 확률을 계산합니다. |

## 실행

```bash
pip install numpy pandas scipy scikit-learn playwright
playwright install chromium

curl -LO https://raw.githubusercontent.com/databricks/Spark-The-Definitive-Guide/master/data/retail-data/all/online-retail-dataset.csv
python3 recommend.py      # 결과를 results.json에 저장
python3 quiz.py
python3 pixel_lab.py      # openssl 필요. 내 컴퓨터 안에서만 돕니다
python3 coincidence.py
```

## 결과 (2026-12-26, 리눅스 CPU, 파이썬 3.13)

앞 9개월의 구매 기록으로 배우고, 뒤 3개월에 새 상품을 산 고객 1,782명으로 확인했습니다. 추천한 10개 중 하나 이상을 처음 산 고객의 비율입니다.

| 추천 방법 | 비율 |
| --- | --- |
| 무작위 | 11.4% |
| 인기 상품 | 33.0% |
| 비슷한 고객 | 47.6% |

- **네 개 중 고르기:** 5,197문제에서 비슷한 고객을 보고 고르면 39.2%(±1.3%)를 맞혔습니다. 아무렇게나 찍으면 25%입니다.
- **추적 픽셀:** 제3자 쿠키를 허용하면 두 사이트의 기록에 같은 번호가 남았고, 차단하면 서로 다른 번호가 남았습니다.
- **우연:** 하루에 10가지를 말하고 광고 100개를 보며 한 쌍이 맞을 확률이 5,000분의 1이라고 두면, 일주일에 한 번 이상 겹칠 확률은 75.3%입니다.

## 읽을 때 주의

- 광고 회사의 시스템을 재현한 것이 아닙니다. 작은 온라인 가게의 구매 기록으로 원리만 확인했습니다.
- `quiz.py`는 인기만으로 맞히지 못하도록 오답을 정답과 인기가 비슷한 상품에서 뽑았습니다. 그래서 인기 많은 것을 고르면 15.6%로 찍기보다 낮습니다.
- `coincidence.py`의 숫자는 모두 가정입니다. 직접 바꿔 볼 수 있습니다.
- `camera-shop.test`, `travel-blog.test`, `ads.test`는 실험용 가짜 주소입니다.

## 데이터

[Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (Daqing Chen, UCI Machine Learning Repository, CC BY 4.0). 영국 온라인 선물용품점의 2010년 12월부터 2011년 12월까지 구매 기록입니다. 용량이 커서 이 저장소에는 넣지 않았습니다.
