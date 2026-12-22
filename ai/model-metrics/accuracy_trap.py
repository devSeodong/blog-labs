from sklearn.datasets import load_digits
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_digits(return_X_y=True)      # 손글씨 숫자 1,797장
y = (y == 8).astype(int)                 # 문제: 이 숫자가 8인가?
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.5, stratify=y, random_state=0)

models = {
    "무조건 '8 아님'": DummyClassifier(strategy="most_frequent"),
    "로지스틱 회귀": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
}
for name, m in models.items():
    p = m.fit(Xtr, ytr).predict(Xte)
    print(f"{name}: 정확도 {accuracy_score(yte, p):.3f} / 정밀도 {precision_score(yte, p, zero_division=0):.3f}"
          f" / 재현율 {recall_score(yte, p):.3f} / F1 {f1_score(yte, p):.3f}")
