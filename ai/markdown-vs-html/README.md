# 마크다운과 HTML의 토큰 수 비교

원 글: [마크다운 시대는 정말 끝났을까? AI 결과물을 HTML로 받아 비교해 봤습니다](https://dongseodong.tistory.com/172)

AI의 결과물을 마크다운 대신 HTML로 받으면 토큰이 얼마나 늘어나는지 같은 계획서로 비교했습니다.

## 무엇을 실험했나

- `plan.md`: 가상의 서점 앱 계획서 원본입니다. 86줄입니다.
- `plan-plain.html`: 변환 프로그램으로 태그만 붙였습니다. `count.js`가 만듭니다.
- `plan-styled.html`: 색 막대, 카드, 일정표로 디자인했습니다.
- `plan-interactive.html`: 메뉴, 조절 막대, 복사 버튼을 더했습니다.
- `render.js`, `template.html`: 마크다운에 미리 만든 디자인을 입힙니다. 결과는 `plan-rendered.html`입니다.
- `official.js`: Anthropic이 공개한 HTML 예시 20개의 토큰을 셉니다.
- `diff.sh`: 같은 수정을 했을 때 바뀐 줄이 어떻게 보이는지 비교합니다.

## 실행

```bash
npm install
node count.js                               # 네 형식의 토큰 수
node render.js plan.md plan-rendered.html   # 템플릿 입히기
sh diff.sh                                  # 바뀐 줄 비교

git clone --depth 1 https://github.com/anthropics/html-effectiveness
node official.js html-effectiveness         # 공식 예시 20개
```

`--save`를 붙이면 결과를 `results.json`과 `official.json`에 저장합니다.

## 결과 (2026-12-25, o200k_base)

| 형식 | 토큰 | 마크다운 대비 | CSS | JavaScript |
| --- | ---: | ---: | ---: | ---: |
| 마크다운 | 1,006 | 1.0배 | 0 | 0 |
| 태그만 붙인 HTML | 1,632 | 1.6배 | 0 | 0 |
| 디자인한 HTML | 2,870 | 2.9배 | 1,008 | 0 |
| 조작하는 HTML | 3,467 | 3.4배 | 1,153 | 267 |

공식 예시 20개는 모두 103,382토큰이고, 그중 CSS가 45,977토큰(44%)입니다.

## 읽을 때 주의

- o200k_base는 OpenAI 모델의 토큰 계산 방식입니다. Claude나 Gemini에서는 숫자가 달라집니다.
- 디자인을 얼마나 넣느냐에 따라 배수가 크게 바뀝니다.
- `official.js`의 마크다운은 스타일, 스크립트, SVG 그림을 뺀 글입니다. 화면의 정보를 모두 옮긴 것이 아니므로 그림이나 조작 기능이 많은 예시의 배수는 비교하기 어렵습니다.
- `render.js`는 마크다운 안의 HTML을 그대로 통과시킵니다. 믿을 수 있는 문서에만 쓰세요.
