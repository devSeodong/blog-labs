import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.datasets import load_digits
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier

X, y = load_digits(return_X_y=True)
y = (y == 8).astype(int)                                    # 이 숫자가 8인가?
Xtr, Xre, ytr, yre = train_test_split(X / 16, y, train_size=300, stratify=y, random_state=0)
Xca, Xte, yca, yte = train_test_split(Xre, yre, test_size=0.5, stratify=yre, random_state=0)

# 1) 작은 데이터로 오래 학습시켜 과신하게 만든 뒤, 더는 고치지 않음
model = MLPClassifier((128,), alpha=0, max_iter=1000, tol=0, n_iter_no_change=1000, random_state=0).fit(Xtr, ytr)

def logit(X):                                               # 확률로 바꾸기 직전의 값
    h = np.maximum(X @ model.coefs_[0] + model.intercepts_[0], 0)
    return (h @ model.coefs_[1] + model.intercepts_[1]).ravel()

prob = lambda z, T: 1 / (1 + np.exp(-np.clip(z / T, -500, 500)))

# 2) 보정용 데이터로 T 하나만 찾기 (손실이 가장 작아지는 값)
T = minimize_scalar(lambda t: log_loss(yca, prob(logit(Xca), t)), bounds=(0.1, 50), method="bounded").x

def ece(p, y, bins=10):                                     # 확신과 실제 비율의 차이
    b = np.minimum((p * bins).astype(int), bins - 1)
    return sum(abs(p[b == i].mean() - y[b == i].mean()) * (b == i).mean() for i in range(bins) if (b == i).any())

# 3) 처음 보는 시험 데이터로 확인
z = logit(Xte)
for name, t in (("보정 전", 1), (f"보정 후 (T={T:.1f})", T)):
    p = prob(z, t)
    print(f"{name}: ECE {ece(p, yte):.3f} / 정확도 {accuracy_score(yte, p >= 0.5):.3f} / ROC-AUC {roc_auc_score(yte, z / t):.3f} / 손실 {log_loss(yte, p):.3f}")
    sure = np.maximum(p, 1 - p) >= 0.99
    print(f"   0.99 이상 확신한 답 {sure.sum()}개, 정답률 {((p >= 0.5) == yte)[sure].mean():.3f}, 틀린 답 {((p >= 0.5) != yte)[sure].sum()}개")
