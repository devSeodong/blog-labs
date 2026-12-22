"""AI 모델 성능 지표 실험 E1~E11. 실행: python experiments.py → results.json"""
import json, math, time, warnings
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.stats import binomtest, norm
from sklearn.datasets import load_diabetes, load_digits
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score,
                             mean_absolute_error, mean_squared_error, precision_score, r2_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "llm-07-rag" / "results.json"      # E7, E8, E10은 LLM 뚜껑 열기 ⑦ 실험의 원자료를 다시 계산
OUT = {}
X, y = load_digits(return_X_y=True)          # 손글씨 숫자 1,797장 (8x8)


def show(title, obj):
    print(f"\n[{title}]")
    print(json.dumps(obj, ensure_ascii=False, indent=1) if not isinstance(obj, str) else obj)


# E1. 정확도의 함정: '이 숫자가 8인가?'
y8 = (y == 8).astype(int)
Xa, Xb, ya, yb = train_test_split(X, y8, test_size=0.5, stratify=y8, random_state=0)
dummy = DummyClassifier(strategy="most_frequent").fit(Xa, ya)
model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(Xa, ya)
prob = model.predict_proba(Xb)[:, 1]


def report(pred, score):
    tn, fp, fn, tp = confusion_matrix(yb, pred).ravel()
    return dict(TP=int(tp), FP=int(fp), FN=int(fn), TN=int(tn), 정확도=round(accuracy_score(yb, pred), 3),
                정밀도=round(precision_score(yb, pred, zero_division=0), 3), 재현율=round(recall_score(yb, pred), 3),
                F1=round(f1_score(yb, pred), 3), ROC_AUC=round(roc_auc_score(yb, score), 3),
                PR_AUC=round(average_precision_score(yb, score), 3))


OUT["E1"] = {"시험 문항": len(yb), "8의 개수": int(yb.sum()),
             "항상 '8 아님'": report(dummy.predict(Xb), np.zeros(len(yb))),
             "로지스틱 회귀": report((prob >= 0.5).astype(int), prob),
             "기준선별": {str(t): report((prob >= t).astype(int), prob) for t in (0.05, 0.1, 0.3, 0.5, 0.7, 0.9)}}
show("E1 정확도의 함정", OUT["E1"])
OUT["E1_scores"] = {"p": [round(float(v), 4) for v in prob], "y": yb.tolist()}

# E2. 과적합: 깊이를 늘린 결정 트리
Xa, Xb, ya, yb2 = train_test_split(X, y, test_size=0.3, stratify=y, random_state=0)
OUT["E2"] = []
for d in range(1, 16):
    t = DecisionTreeClassifier(max_depth=d, random_state=0).fit(Xa, ya)
    OUT["E2"].append([d, round(t.score(Xa, ya), 3), round(t.score(Xb, yb2), 3)])
show("E2 깊이, 학습 정확도, 시험 정확도", "\n".join(map(str, OUT["E2"])))

# E3. 데이터 누수: 아무 의미 없는 난수로 정답 맞히기
leak, clean = [], []
for s in range(30):
    r = np.random.default_rng(s)
    Xr, yr = r.normal(size=(100, 5000)), r.permutation(np.repeat([0, 1], 50))
    cv = StratifiedKFold(5, shuffle=True, random_state=s)
    picked = SelectKBest(f_classif, k=20).fit_transform(Xr, yr)          # 전체를 보고 고름 = 누수
    leak.append(cross_val_score(LogisticRegression(), picked, yr, cv=cv).mean())
    pipe = make_pipeline(SelectKBest(f_classif, k=20), LogisticRegression())  # 학습 조각 안에서만 고름
    clean.append(cross_val_score(pipe, Xr, yr, cv=cv).mean())
OUT["E3"] = {"누수 있음 평균": round(np.mean(leak), 3), "누수 없음 평균": round(np.mean(clean), 3), "반복": 30,
             "누수 범위": [round(min(leak), 2), round(max(leak), 2)], "정상 범위": [round(min(clean), 2), round(max(clean), 2)]}
show("E3 데이터 누수", OUT["E3"])

# E4. 한 번 나눠 재기 vs 5-겹 교차검증 (데이터 200장만 썼을 때)
idx = np.random.default_rng(0).choice(len(y), 200, replace=False); Xs, ys = X[idx], y[idx]
m = lambda: DecisionTreeClassifier(max_depth=10, random_state=0)
one, five = [], []
for s in range(200):
    a, b, c, d = train_test_split(Xs, ys, test_size=0.2, random_state=s); one.append(m().fit(a, c).score(b, d))
    five.append(cross_val_score(m(), Xs, ys, cv=StratifiedKFold(5, shuffle=True, random_state=s)).mean())
OUT["E4"] = {k: {"평균": round(np.mean(v), 3), "최소": round(min(v), 3), "최대": round(max(v), 3), "표준편차": round(np.std(v), 3)}
             for k, v in (("한 번 나누기", one), ("5겹 교차검증", five))}
show("E4 나누는 운", OUT["E4"])

# E5. 보정(calibration): 확신 90%면 정말 90% 맞을까
def ece(p, ok, bins=10):
    e, rows = 0, []
    for i in range(bins):
        k = (p > i / bins) & (p <= (i + 1) / bins)
        if k.sum():
            rows.append([round((i + .5) / bins, 2), int(k.sum()), round(p[k].mean(), 3), round(ok[k].mean(), 3)])
            e += k.sum() / len(p) * abs(p[k].mean() - ok[k].mean())
    return round(e, 3), rows


OUT["E5"] = {}
for name, clf in (("나이브 베이즈", GaussianNB()), ("로지스틱 회귀", make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)))):
    P = clf.fit(Xa, ya).predict_proba(Xb); p, ok = P.max(1), P.argmax(1) == yb2
    e, rows = ece(p, ok)
    OUT["E5"][name] = {"정확도": round(ok.mean(), 3), "평균 확신": round(p.mean(), 3), "ECE": e, "구간[중심,개수,확신,정답률]": rows,
                       "확신 0.99 이상": [int((p >= .99).sum()), round(ok[p >= .99].mean(), 3)]}
show("E5 보정", OUT["E5"])

# E6. 회귀: 당뇨병 진행 지수 예측
Xd, yd = load_diabetes(return_X_y=True)
a, b, c, d = train_test_split(Xd, yd, test_size=0.3, random_state=0)
reg = lambda t, p: dict(MAE=round(mean_absolute_error(t, p), 1), RMSE=round(mean_squared_error(t, p) ** .5, 1), R2=round(r2_score(t, p), 3))
pl = LinearRegression().fit(a, c).predict(b); big = pl.copy(); big[0] += 1000
OUT["E6"] = {"항상 평균": reg(d, DummyRegressor().fit(a, c).predict(b)), "선형 회귀": reg(d, pl), "선형 회귀 + 큰 실수 1건": reg(d, big), "n": len(d)}
show("E6 회귀", OUT["E6"])

# E7. 검색 순위: 가상 매뉴얼 24조, 질문 16개 (LLM 뚜껑 열기 7편 실험의 원자료)
rows = json.load(open(RAW, encoding="utf-8"))["E1"]["rows"]
names = {"bm25": "BM25", "nomic-embed-text": "nomic-embed-text", "hybrid": "하이브리드", "bge-m3": "bge-m3"}
R = {v: [r[k] for r in rows] for k, v in names.items()}
mean = lambda v: round(float(np.mean(list(v))), 3)
OUT["E7"] = {n: {**{f"R@{k}": mean(r <= k for r in v) for k in (1, 3, 5)}, "MRR": mean(1 / r for r in v),
                 "nDCG@10": mean(1 / math.log2(r + 1) if r <= 10 else 0 for r in v), "등수": v} for n, v in R.items()}
show("E7 검색", "\n".join(f"{n}: {v}" for n, v in OUT["E7"].items()))


# E8. 문항 수와 신뢰구간
def wilson(k, n):
    ci = binomtest(k, n).proportion_ci(method="wilson"); return [round(ci.low, 3), round(ci.high, 3)]


def paired(a, b):   # 같은 문항을 푼 두 모델: 한쪽만 맞힌 문항만 비교 (맥니마 정확 검정)
    x, w = sum(i and not j for i, j in zip(a, b)), sum(j and not i for i, j in zip(a, b))
    return {"A만 맞힘": x, "B만 맞힘": w, "p": round(binomtest(x, x + w).pvalue, 4) if x + w else 1.0}


hit = lambda n: [r == 1 for r in R[n]]
OUT["E8"] = {"8문항 8개": wilson(8, 8), "8문항 7개": wilson(7, 8), "KURE vs bge-m3 (8문항)": paired([1] * 8, [1] * 7 + [0]),
             "bge-m3 vs BM25 (16문항)": paired(hit("bge-m3"), hit("BM25")), "BM25 vs nomic (16문항)": paired(hit("BM25"), hit("nomic-embed-text")),
             "정답률 90%의 구간": {str(n): wilson(round(.9 * n), n) for n in (10, 30, 100, 300, 1000, 3000)}}
def need(p1, p2, power=.8):  # 서로 다른 문항을 풀었다고 볼 때 모델당 필요한 문항 수
    z = norm.ppf(.975) + norm.ppf(power); return math.ceil(z * z * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2)
OUT["E8"]["필요 문항 수"] = {f"{a:.0%} vs {b:.0%}": need(a, b) for a, b in ((.7, .9), (.8, .9), (.85, .9), (.88, .9), (.89, .9))}
rng = np.random.default_rng(0)
OUT["E8"]["실력 90% vs 85%, B가 이기거나 비길 확률"] = {str(n): round(float(np.mean(rng.binomial(n, .85, 200000) >= rng.binomial(n, .9, 200000))), 3) for n in (8, 30, 100, 300, 1000)}
show("E8 문항 수", OUT["E8"])

# E9. 글자 겹침 점수의 함정
import sacrebleu
def lcs(a, b):
    t = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, u in enumerate(a):
        for j, v in enumerate(b): t[i + 1][j + 1] = t[i][j] + 1 if u == v else max(t[i][j + 1], t[i + 1][j])
    return t[-1][-1]
def f1(o, a, b): return 0 if not o else 2 * (o / a) * (o / b) / (o / a + o / b)
ref = "연차는 사용일 3일 전까지 신청해야 합니다."
cands = {"뜻이 같은 다른 말": "휴가를 쓰려면 적어도 사흘 전에는 올려 주세요.", "숫자 하나 틀림": "연차는 사용일 7일 전까지 신청해야 합니다.",
         "뜻이 반대": "연차는 사용일 3일 전까지 신청하지 않아도 됩니다."}
OUT["E9"] = {"정답": ref, "후보": {}}
for k, c in cands.items():
    r, h = ref.split(), c.split(); o = sum((Counter(r) & Counter(h)).values())
    OUT["E9"]["후보"][k] = {"문장": c, "BLEU(글자)": round(sacrebleu.sentence_bleu(c, [ref], tokenize="char").score, 1),
        "chrF": round(sacrebleu.sentence_chrf(c, [ref]).score, 1), "ROUGE-L(글자)": round(100 * f1(lcs(ref, c), len(ref), len(c)), 1), "단어 F1": round(100 * f1(o, len(r), len(h)), 1)}
show("E9 글자 겹침", OUT["E9"])

# E10. 답에 '정답 문자열'이 있는지로 채점하기 (7편 RAG 답변 원자료)
raw = json.load(open(RAW, encoding="utf-8"))["E4"]
OUT["E10"] = {k: {"통과": v["rag_ok"], "문항": v["n"], "실패": [[x["q"], x["ans"], x["rag"]] for x in v["rows"] if not x["rag_ok"]]} for k, v in raw.items()}
show("E10 문자열 채점", OUT["E10"])

# E11. 지연 시간: 평균 하나로는 안 보이는 꼬리
knn = KNeighborsClassifier().fit(Xa, ya); knn.predict(Xb[:1]); T = []
for i in range(3000):
    s = time.perf_counter(); knn.predict(Xb[i % len(Xb)][None]); T.append((time.perf_counter() - s) * 1000)
OUT["E11"] = {k: round(float(v), 2) for k, v in (("평균", np.mean(T)), ("p50", np.percentile(T, 50)), ("p95", np.percentile(T, 95)), ("p99", np.percentile(T, 99)), ("최대", max(T)))}
show("E11 지연 시간(ms)", OUT["E11"])
json.dump(OUT, open(HERE / "results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
