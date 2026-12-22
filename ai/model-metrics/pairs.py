from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_digits(return_X_y=True)
y = (y == 8).astype(int)
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.5, stratify=y, random_state=0)
m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(Xtr, ytr)
s = m.decision_function(Xte)

eight, other = s[yte == 1], s[yte == 0]
win = sum((a > other).sum() + 0.5 * (a == other).sum() for a in eight)   # 8이 더 높으면 1점, 비기면 0.5점
total = len(eight) * len(other)
print(f"8 {len(eight)}장 x 다른 숫자 {len(other)}장 = {total:,}쌍")
print(f"8의 점수가 더 높은 쌍: {win:,.0f} → {win / total:.4f}")
print(f"scikit-learn roc_auc_score: {roc_auc_score(yte, s):.4f}")
