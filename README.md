# blog-labs

[서동이의 개발일기](https://dongseodong.tistory.com/) 블로그 글을 쓰면서 직접 돌린 실험 코드를 모아 둔 저장소입니다.

글에서는 결과와 해석을 설명하고, 여기에는 그 숫자를 만든 코드와 원자료를 둡니다. 글을 읽다가 "정말 그렇게 나올까?" 싶을 때 그대로 돌려 보실 수 있습니다. 폴더 하나가 글 하나이고, 폴더마다 README에 무엇을 실험했는지, 어떻게 실행하는지, 어떤 결과가 나왔는지 적어 두었습니다.

## 실험 목록

### AI

| 글 | 폴더 | 무엇을 실험했나 | 실행 환경 |
| --- | --- | --- | --- |
| [LLM 뚜껑 열기 ④ - 같은 AI인데 왜 답변이 다를까?](https://dongseodong.tistory.com/118) | [ai/llm-04-prompting](ai/llm-04-prompting) | Temperature, 예시 개수(ICL), 아첨, 프롬프트 형식 | Ollama |
| [AI에게 일 잘 시키는 프롬프트 쓰는 법](https://dongseodong.tistory.com/120) | [ai/prompt-engineering](ai/prompt-engineering) | 4칸 프롬프트, 역할 vs 기준, JSON 스키마, 의견 위치, 긴 자료 속 질문 위치 | Ollama |
| [LLM 뚜껑 열기 ⑤ - 왜 모르는 것도 아는 척할까?](https://dongseodong.tistory.com/122) | [ai/llm-05-hallucination](ai/llm-05-hallucination) | 없는 책의 작가 묻기, 말로 한 확신 vs 토큰 확률, 답의 일관성 | Ollama |
| [LLM 뚜껑 열기 ⑥ - 왜 어제 한 말을 기억 못할까?](https://dongseodong.tistory.com/131) | [ai/llm-06-memory](ai/llm-06-memory) | 무상태, 컨텍스트 창 넘침, 요약 메모 | Ollama |
| [LLM 뚜껑 열기 ⑦ - AI에게 책 한 권을 읽히면 새로운 지식을 얻을까?](https://dongseodong.tistory.com/151) | [ai/llm-07-rag](ai/llm-07-rag) | 키워드 vs 임베딩 검색, RAG 전후, 청크 크기, 리랭킹, 틀린 자료 | Ollama |
| [LLM 뚜껑 열기 ⑧ - 말만 하던 AI는 어떻게 행동하게 됐을까?](https://dongseodong.tistory.com/160) | [ai/llm-08-tools](ai/llm-08-tools) | 도구 호출 전후, 도구 이름·설명·개수, 오류 문구, 숨은 지시, MCP 서버와 호스트 | Ollama |
| [LLM 뚜껑 열기 ⑨ - AI는 어떻게 스스로 계획하고 수행할까?](https://dongseodong.tistory.com/185) | [ai/llm-09-agent](ai/llm-09-agent) | 심부름 길이별 성공, 계획과 생각 쓰기, 예상 밖의 오류, 멈추기, 돌아보기 | Ollama |
| [LLM 뚜껑 열기 ⑩ - 여러 AI에게 시키면 더 잘할까?](https://dongseodong.tistory.com/186) | [ai/llm-10-multi-agent](ai/llm-10-multi-agent) | 다수결과 토론, 나눠 맡기기, 말 전달, 틀린 답 따라가기, 팀 심부름 | Ollama |
| LLM 뚜껑 열기 ⑪ - AI는 자기 답이 틀린 걸 알아낼까? (발행 예정) | [ai/llm-11-self-check](ai/llm-11-self-check) | 스스로 다시 보기, 다른 AI의 채점, 순서 바꿔 고르기, 코드 실행으로 확인 | Ollama |
| [Vision AI 뚜껑 열기 ① - AI에게 고양이는 고양이로 보이지 않는다](https://dongseodong.tistory.com/124) | [ai/vision-01-pixels](ai/vision-01-pixels) | 사진 = 숫자 배열, 텐서 변환, 1픽셀 이동의 숫자 차이 | CPU |
| [Vision AI 뚜껑 열기 ② - 숫자끼리 빼봤더니 그림의 윤곽선이 나타났다](https://dongseodong.tistory.com/129) | [ai/vision-02-cnn](ai/vision-02-cnn) | 소벨 필터 직접 계산, VGG16 이동·뒤집기, MNIST 작은 CNN | CPU |
| [Vision AI 뚜껑 열기 ③ - 그림도 문장처럼 토큰으로 쪼갤 수 있을까?](https://dongseodong.tistory.com/133) | [ai/vision-03-vit](ai/vision-03-vit) | NumPy로 짠 ViT-B/16, 어텐션, 조각 섞기와 위치 임베딩 | CPU |
| [Vision AI 뚜껑 열기 ④ - AI는 어떻게 사진과 단어가 같은 의미라는 것을 알까?](https://dongseodong.tistory.com/152) | [ai/vision-04-clip](ai/vision-04-clip) | CLIP 사진-글 유사도, 제로샷, 글로 사진 찾기, 개수·좌우·글자 한계 | CPU |
| [생성형 AI 뚜껑 열기 ① - AI는 그림을 그리기 위해 먼저 그림을 망가뜨린다](https://dongseodong.tistory.com/175) | [ai/generative-01-diffusion](ai/generative-01-diffusion) | 낙서로 확산 모델 학습, 나눠 지우는 횟수, 망가뜨린 사진 되돌리기, 외운 그림 찾기 | CPU, 맥 미니 |
| 생성형 AI 뚜껑 열기 ② - AI는 사실 픽셀에 그림을 그리지 않는다? (발행 예정) | [ai/generative-02-latent](ai/generative-02-latent) | 사진 압축·복원과 작은 한글, JPEG 비교, 잠재 숫자 섞기, 낙서 VAE와 잠재 확산 | CPU, Diffusers |
| 생성형 AI 뚜껑 열기 ③ - '파란 후드티'라는 말은 어떻게 그림이 될까? (발행 예정) | [ai/generative-03-condition](ai/generative-03-condition) | 시드와 낱말 바꾸기, CFG 세기, 한국어 문장, 그리는 도중 문장 바꾸기, 낱말별 어텐션, 물건이 빠지는 비율 | CPU, Diffusers |
| [AI 모델 성능 지표 정리 - 정확도 90%인데 쓸모없는 모델이 있습니다](https://dongseodong.tistory.com/158) | [ai/model-metrics](ai/model-metrics) | 정확도의 함정, ROC-AUC, 과적합, 데이터 누수, 과신과 보정, 검색 지표, 문항 수와 신뢰구간 | CPU |
| [AI 텍스트 워터마크 - textGrain으로 본 원리와 한계](https://dongseodong.tistory.com/128) | [ai/text-watermark](ai/text-watermark) | 길이·엔트로피·편집에 따른 검출률, 키를 아는 사람 | CPU |
| [AI의 뇌를 해부하다 ① - 숫자를 움직였더니 사람이 웃기 시작했다](https://dongseodong.tistory.com/132) | [ai/latent-space-01](ai/latent-space-01) | NumPy VAE 잠재공간에서 미소·나이·안경 방향 찾기 | CPU |
| [AI의 뇌를 해부하다 ② - AI의 성격도 숫자 하나로 바꿀 수 있을까?](https://dongseodong.tistory.com/173) | [ai/steering-02](ai/steering-02) | 활성화 스티어링으로 김치찌개·아첨 방향 더하기, 무작위 방향 비교, 말투까지 바뀌는 부작용 | CPU, Transformers |
| AI의 뇌를 해부하다 ③ - 숫자만 가르쳤는데 다른 AI의 성격을 닮아버렸다 (발행 예정) | [ai/subliminal-03](ai/subliminal-03) | 노이즈만 보고 숫자 읽기 배우기, 틀린 버릇이 옮는지, 부엉이 취향이 옮는지 | CPU, Transformers |
| AI의 뇌를 해부하다 ④ - AI에게도 착시 현상이 일어날까? (발행 예정) | [ai/adversarial-04](ai/adversarial-04) | 보이지 않는 노이즈로 사진 분류 AI 속이기, 무작위 노이즈 비교, 착시 그림, 틀린 이름표로 가르치기 | CPU, timm, Transformers |
| [AI 실험실 ① - 밑바닥부터 만들어보는 나만의 이미지 AI](https://dongseodong.tistory.com/176) | [ai/lab-01-tiny-cnn](ai/lab-01-tiny-cnn) | NumPy로 짠 CNN, 픽셀 섞기, 무작위 필터, 그림 옮기기, 학습 자료의 양 | CPU |
| [AI 실험실 ② - 같은 LLM인데 PDF 읽는 방식을 바꿨더니 정확도가 달라졌다](https://dongseodong.tistory.com/181) | [ai/lab-02-pdf-benchmark](ai/lab-02-pdf-benchmark) | 글자 추출·간격 맞춤·마크다운·OCR·사진 비교, 빈칸과 합친 칸, 비슷한 낱말 혼동 | Ollama |
| AI 실험실 ③ - AI의 잠재공간에 직접 들어가 보았다 (발행 예정) | [ai/lab-03-latent-walk](ai/lab-03-latent-walk) | StyleGAN2 얼굴에서 미소·나이·안경 방향 찾기, 딸려 온 안경 떼기, 층 고르기, 보간 | CPU |
| [AI Agent 뚜껑 열기 ① - AI는 이제 질문을 기다리지 않는다](https://dongseodong.tistory.com/159) | [ai/agent-01-api-vs-gui](ai/agent-01-api-vs-gui) | API 요청 vs 화면 클릭, 화면이 바뀌었을 때의 실패 | CPU, Playwright |
| AI Agent 뚜껑 열기 ② - AI는 어떻게 마우스를 움직일까? (발행 예정) | [ai/agent-02-click](ai/agent-02-click) | 버튼 크기별 클릭, 좌표·번호표·화면 구조, 예약 끝까지 하기, 늦게 뜬 공지 | Ollama, Playwright |
| AI Agent 뚜껑 열기 ③ - 내가 잠든 사이에도 AI는 어떻게 일할까? (발행 예정) | [ai/agent-03-night](ai/agent-03-night) | 작업자 강제 종료 후 이어하기, 중복 알림 막기, 어제 알린 글 기억하기 | CPU, llama.cpp |
| [OpenAI 에이전트 결혼식 사건, AI에게 자아가 생긴 걸까? (EIM1 보고서 정리)](https://dongseodong.tistory.com/164) | [ai/goal-drift-tiny-lm](ai/goal-drift-tiny-lm) | 파라미터 60만 개짜리 언어모델 학습, 권한 알림 규칙 비교 | CPU |
| [에이전트 결혼식 후속편, 공개된 노래와 아팠던 딸 (OpenAI EIM1 후속 보고서)](https://dongseodong.tistory.com/168) | [ai/agent-timing-notes](ai/agent-timing-notes) | 두 프로그램이 기다린 시간만으로 음 전하기, 시간 차이별 정답률 | 표준 라이브러리 |
| [Looped Transformer 원리 - 같은 층을 세 번 돌리면 AI가 더 똑똑해질까?](https://dongseodong.tistory.com/187) | [ai/looped-transformer](ai/looped-transformer) | 한 바퀴에 한 단계씩 풀기, 배운 것보다 긴 문제, 외우는 양, 바퀴 수를 바꾼 언어모델 | CPU |
| [마크다운 시대는 정말 끝났을까? AI 결과물을 HTML로 받아 비교해 봤습니다](https://dongseodong.tistory.com/172) | [ai/markdown-vs-html](ai/markdown-vs-html) | 같은 계획서의 형식별 토큰 수, 공식 예시 20개, 템플릿 입히기 | Node.js |
| [말만 했는데 광고가 뜨는 이유 - 스마트폰은 정말 듣고 있을까?](https://dongseodong.tistory.com/169) | [ai/phone-listening](ai/phone-listening) | 비슷한 고객의 구매 기록으로 추천하기, 추적 픽셀, 우연히 겹칠 확률 | CPU, Playwright |
| [AI는 내 욕구를 맞힐까, 만들까? - 광고가 없어도 샀을 사람 찾기](https://dongseodong.tistory.com/177) | [ai/phone-listening-02-uplift](ai/phone-listening-02-uplift) | 메일이 없어도 샀을 사람 세기, 맞히는 AI와 바꾸는 AI의 상위 20% 비교, 부트스트랩 | CPU |
| [LLM은 외부 지식을 어떻게 가져올까 - RAG부터 GraphRAG, Text-to-SQL, CAG, Agentic RAG까지 총정리](https://dongseodong.tistory.com/188) | [ai/knowledge-access](ai/knowledge-access) | 같은 자료와 모델로 질문 48개를 열한 가지 방식으로 풀기: 유형별 정답 수, 시간, 준비 비용 | llama.cpp, numpy, networkx, kuzu |

### Computer Science

| 글 | 폴더 | 무엇을 실험했나 | 실행 환경 |
| --- | --- | --- | --- |
| [영지식 증명이란? 비밀을 숨긴 채 증명하는 원리](https://dongseodong.tistory.com/119) | [cs/zero-knowledge-proof](cs/zero-knowledge-proof) | 슈노르 프로토콜, 시뮬레이터, 피아트-샤미르 | 표준 라이브러리 |
| [양자내성암호(PQC)란? 격자 암호 원리와 NIST 전환 일정](https://dongseodong.tistory.com/123) | [cs/post-quantum-crypto](cs/post-quantum-crypto) | LWE 장난감 암호, ML-KEM-768·ML-DSA-65 | CPU |
| [카프카(Kafka)란? RabbitMQ·Redis와 직접 비교 - 분산 시스템 해부하기 0편](https://dongseodong.tistory.com/162) | [cs/kafka-flow](cs/kafka-flow) | 순서, 컨슈머 늘리기, 늦게 온 구독자, 컨슈머·브로커 강제 종료. [눌러 보는 화면](https://devseodong.github.io/blog-labs/cs/kafka-flow/) | Docker |
| [분산 시스템이란? 서버를 여러 대로 나누는 이유 \| 분산 시스템 해부하기 1편](https://dongseodong.tistory.com/182) | [cs/why-distributed](cs/why-distributed) | 서버 1~6대의 처리량, 같은 재고 한 줄의 병목, 주문 도중에 서버 끄기, 장바구니와 재고가 어긋나는 이유 | Docker |
| 멱등성이란? 응답이 없을 때 두 번 결제하지 않는 법 \| 분산 시스템 해부하기 2편 (발행 예정) | [cs/retry-idempotency](cs/retry-idempotency) | 결제의 답만 끊기, 타임아웃별 이중 결제, 멱등 키의 동시 요청과 서버 종료, 재시도 폭주와 지터 | Docker |
| [[쿠버네티스 뚜껑 열기 01] 서버 한 대에 프로그램 여러 개를 실행하면 안 될까?](https://dongseodong.tistory.com/174) | [cs/k8s-01-memory](cs/k8s-01-memory) | 메모리 부족 때 종료되는 프로그램, ulimit·종료 점수·감시 프로그램·cgroup 비교 | 리눅스 가상 서버 |
| [[쿠버네티스 뚜껑 열기 02] 가상머신이 있는데 왜 Docker가 등장했을까?](https://dongseodong.tistory.com/180) | [cs/k8s-02-vm-container](cs/k8s-02-vm-container) | 가상머신과 컨테이너의 커널·메모리 비교, 이미지 층, 커널이 멈출 때 | Docker가 있는 리눅스 |
| [쿠버네티스 뚜껑 열기 03] Docker만으로는 무엇이 부족했을까? (발행 예정) | [cs/k8s-03-docker-limits](cs/k8s-03-docker-limits) | 재시작 정책의 한계, 컨테이너 늘리기, 롤링 배포, 서버 고장과 관리 스크립트 | Docker가 있는 리눅스 |
| [[CS 심화 B01] 컴퓨터가 만드는 무작위 숫자는 정말 무작위일까?](https://dongseodong.tistory.com/179) | [cs/b01-randomness](cs/b01-randomness) | 값 두 개로 java.util.Random 예측, 시각 씨앗 인증번호 좁히기, 메르센 트위스터 복원, 통계 검사 | JDK 21, 파이썬 |

### 산업별 IT 해부하기

| 글 | 폴더 | 무엇을 실험했나 | 실행 환경 |
| --- | --- | --- | --- |
| [10만 원 송금과 10만 원 주문은 무엇이 다를까? \| 산업별 IT 해부하기 0편](https://dongseodong.tistory.com/178) | [service-anatomy/transfer-vs-order](service-anatomy/transfer-vs-order) | 답이 오지 않는 송금과 주문을 되돌리기·조회·재시도·취소로 처리했을 때 어긋나는 건수 | 표준 라이브러리 |
| 친구에게 10만 원을 송금하면? 은행의 채널계·계정계·정보계 \| 산업별 IT 해부하기 1편 (발행 예정) | [service-anatomy/transfer-flow](service-anatomy/transfer-flow) | 세 시스템을 나눈 작은 은행에서 하나씩 껐을 때 되는 일과, 통계를 돌리는 곳에 따른 송금 시간 | Docker, PostgreSQL |

## 실행 환경

- **Python 3.10 이상.** 폴더마다 필요한 패키지를 README에 적어 두었습니다.
- **Ollama 실험**(LLM 시리즈, 프롬프트)은 [Ollama](https://ollama.com)를 설치하고 아래 두 모델을 받은 뒤 실행합니다. 파이썬 표준 라이브러리만 씁니다. 저는 집에 있는 맥 미니에서 돌렸습니다.

  ```bash
  ollama pull qwen2.5:7b
  ollama pull llama3.2:3b
  ```

- **CPU 실험**은 GPU 없이 노트북에서 돌아갑니다. 큰 모델 가중치(VGG16, ViT)는 처음 실행할 때 내려받습니다.

## 읽을 때 주의

- 여기 실험은 원리를 눈으로 확인하기 위한 작은 실험이지, 모델의 실력을 비교하는 벤치마크가 아닙니다. 문항 수가 수십 개 수준이고, 작은 오픈웨이트 모델만 썼습니다.
- LLM 실험은 temperature 0과 시드를 고정했지만, Ollama 버전이나 하드웨어가 다르면 숫자가 조금 달라질 수 있습니다. 글의 숫자는 각 폴더 README에 적은 날짜에 돌린 결과입니다.
- 채점을 손으로 고친 경우(번호 없이 문장으로 답한 경우 등)는 해당 README에 적어 두었습니다.

새 글에서 실험을 하면 폴더를 계속 추가합니다.

## 라이선스

코드는 [MIT](LICENSE)입니다. 실험에 쓴 사진은 scikit-image의 CC0 예제 사진이고, 모델 가중치와 textGrain은 각 원 저작자의 라이선스를 따릅니다.
