import numpy as np
from sklearn.datasets import load_digits
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier

X, y = load_digits(return_X_y=True)
Xtr, Xte, ytr, yte = train_test_split(X / 16, y, train_size=300, stratify=y, random_state=0)
m = MLPClassifier((128,), learning_rate_init=0.003, alpha=0, random_state=0)
for epoch in range(1, 1001):
    m.partial_fit(Xtr, ytr, classes=np.arange(10))
    if epoch in (10, 30, 100, 300, 1000):
        p = m.predict_proba(Xte); hit = p.argmax(1) == yte
        print(f"{epoch:4d}번 | 학습 정확도 {m.score(Xtr, ytr):.3f} 손실 {log_loss(ytr, m.predict_proba(Xtr)):.4f}"
              f" | 시험 정확도 {hit.mean():.3f} 손실 {log_loss(yte, p):.3f} | 틀린 답의 평균 확신 {p.max(1)[~hit].mean():.3f}")
