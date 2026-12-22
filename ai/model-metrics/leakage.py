import numpy as np
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline

leak, clean = [], []
for seed in range(30):
    r = np.random.default_rng(seed)
    X = r.normal(size=(100, 5000))                      # 의미 없는 난수 특징 5,000개
    y = r.permutation(np.repeat([0, 1], 50))            # 정답도 무작위
    cv = StratifiedKFold(5, shuffle=True, random_state=seed)

    # 잘못: 전체 데이터(시험 문제 포함)를 보고 좋은 특징 20개를 고른 뒤 교차검증
    X20 = SelectKBest(f_classif, k=20).fit_transform(X, y)
    leak.append(cross_val_score(LogisticRegression(), X20, y, cv=cv).mean())

    # 올바름: 특징 고르기도 학습 조각 안에서만
    pipe = make_pipeline(SelectKBest(f_classif, k=20), LogisticRegression())
    clean.append(cross_val_score(pipe, X, y, cv=cv).mean())

print(f"누수 있음 {np.mean(leak):.3f} / 누수 없음 {np.mean(clean):.3f}")
