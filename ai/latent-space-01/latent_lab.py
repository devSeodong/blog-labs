"""AI의 뇌를 해부하다 ① 실습: 작은 '얼굴 공장'의 잠재공간에서 미소·나이·안경 방향 찾기
필요: pip install numpy scikit-learn pillow   (노트북 CPU에서 1~2분)
"""
import numpy as np
from PIL import Image, ImageDraw
from sklearn.svm import LinearSVC
from sklearn.linear_model import Ridge
from sklearn.decomposition import PCA

S = 40                      # 그림 한 장 = 40x40 = 1,600개 숫자
rng = np.random.default_rng(0)

def draw_face(smile, age, glasses, width, pose):
    """smile -1(찡그림)~1(활짝), age 0(젊음)~1(나이 듦), glasses 0/1, pose -1(왼쪽)~1(오른쪽)"""
    k = 4                                    # 4배 크게 그린 뒤 줄여서 부드럽게
    im = Image.new("L", (S * k, S * k), 250)
    d = ImageDraw.Draw(im)
    cx, cy, rx, ry = 20 * k, 21 * k, (13 + 3 * width) * k, 16 * k
    fx = cx + pose * 4 * k                                                        # 고개를 돌리면 눈·입이 옆으로
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=215)                    # 얼굴
    hair = int(40 + 170 * age)                                                    # 나이 들면 머리가 밝아짐(흰머리)
    d.chord([cx - rx, cy - ry - 2 * k, cx + rx, cy + ry * 0.2], 180, 360, fill=hair)
    for i in range(int(round(age * 3))):                                          # 이마 주름
        y = cy - 6 * k + i * 2 * k
        d.line([fx - 6 * k, y, fx + 6 * k, y], fill=120, width=k // 2)
    er = 2.0 * k
    for ex in (fx - 5.5 * k, fx + 5.5 * k):                                      # 눈
        d.ellipse([ex - er, cy - er, ex + er, cy + er], fill=20)
        if glasses:
            g = 3.6 * k
            d.ellipse([ex - g, cy - g, ex + g, cy + g], outline=0, width=k)
    if glasses:
        d.line([fx - 1.9 * k, cy, fx + 1.9 * k, cy], fill=0, width=k)
    my, w = cy + 8.5 * k, 7 * k                                                   # 입: 곡선의 휨 = 미소
    pts = [(fx + t * w, my - smile * 4 * k * (t * t - 0.5)) for t in np.linspace(-1, 1, 25)]
    d.line(pts, fill=30, width=int(2.2 * k), joint="curve")
    return np.asarray(im.resize((S, S), Image.LANCZOS), dtype=np.float32) / 255.0

def sample(n):
    smile = rng.uniform(-1, 1, n)
    age = rng.uniform(0, 1, n)
    glasses = (rng.uniform(0, 1, n) < 0.1 + 0.7 * age).astype(int)   # 데이터의 편향: 나이 들수록 안경을 더 많이 씀
    width, pose = rng.uniform(0, 1, n), rng.uniform(-1, 1, n)
    X = np.stack([draw_face(*a).ravel() for a in zip(smile, age, glasses, width, pose)])
    return X, np.stack([smile, age, glasses, width, pose], 1)

X, F = sample(12000)
print(f"데이터: 얼굴 {len(X)}장, 한 장에 숫자 {X.shape[1]}개")
print(f"안경 쓴 비율: 젊은 쪽(age<0.3) {F[F[:,1]<0.3,2].mean():.0%}, 나이 든 쪽(age>0.7) {F[F[:,1]>0.7,2].mean():.0%}")

# 1) 작은 VAE(변분 오토인코더): 1,600개 숫자 -> 잠재 벡터 8개 -> 다시 1,600개
#    numpy만으로 직접 짠 버전. 잠재 벡터가 표준정규분포를 따르도록 KL 항으로 묶어 둔다.
class VAE:
    def __init__(s, d=S * S, h=256, k=8, seed=0):
        r = np.random.default_rng(seed)
        init = lambda a, b: r.normal(0, 1 / np.sqrt(a), (a, b))
        s.p = dict(W1=init(d, h), b1=np.zeros(h), Wm=init(h, k), bm=np.zeros(k), Wv=init(h, k) * 0.1, bv=np.zeros(k),
                   W3=init(k, h), b3=np.zeros(h), W4=init(h, d), b4=np.zeros(d))
        s.m = {n: np.zeros_like(v) for n, v in s.p.items()}; s.v = {n: np.zeros_like(v) for n, v in s.p.items()}; s.t = 0
    def encode(s, x):
        h = np.tanh(x @ s.p["W1"] + s.p["b1"])
        return h @ s.p["Wm"] + s.p["bm"]
    def decode(s, z):
        g = np.tanh(z @ s.p["W3"] + s.p["b3"])
        return 1 / (1 + np.exp(-(g @ s.p["W4"] + s.p["b4"])))
    def step(s, x, beta=1.0, lr=1e-3):
        p, B = s.p, len(x)
        h = np.tanh(x @ p["W1"] + p["b1"]); mu = h @ p["Wm"] + p["bm"]; lv = np.clip(h @ p["Wv"] + p["bv"], -8, 4)
        eps = rng.standard_normal(mu.shape); sd = np.exp(0.5 * lv); z = mu + sd * eps
        g = np.tanh(z @ p["W3"] + p["b3"]); xh = 1 / (1 + np.exp(-(g @ p["W4"] + p["b4"])))
        da4 = (xh - x) / B                                   # 픽셀 복원 오차(BCE)의 기울기
        dg = da4 @ p["W4"].T * (1 - g ** 2); dz = dg @ p["W3"].T
        dmu = dz + beta * mu / B; dlv = dz * eps * 0.5 * sd + beta * 0.5 * (np.exp(lv) - 1) / B
        dh = (dmu @ p["Wm"].T + dlv @ p["Wv"].T) * (1 - h ** 2)
        grads = dict(W1=x.T @ dh, b1=dh.sum(0), Wm=h.T @ dmu, bm=dmu.sum(0), Wv=h.T @ dlv, bv=dlv.sum(0),
                     W3=z.T @ dg, b3=dg.sum(0), W4=g.T @ da4, b4=da4.sum(0))
        s.t += 1
        for n, gr in grads.items():                          # Adam
            s.m[n] = 0.9 * s.m[n] + 0.1 * gr; s.v[n] = 0.999 * s.v[n] + 0.001 * gr ** 2
            p[n] -= lr * (s.m[n] / (1 - 0.9 ** s.t)) / (np.sqrt(s.v[n] / (1 - 0.999 ** s.t)) + 1e-8)

vae = VAE()
for epoch in range(40):
    for idx in np.array_split(rng.permutation(len(X)), len(X) // 128):
        vae.step(X[idx])
encode, decode = vae.encode, vae.decode
Z = encode(X)
print(f"복원 오차(MSE): {np.mean((decode(Z) - X) ** 2):.4f}")

# 그림을 보고 속성을 재는 '판정기' (논문에서 ResNet 속성 예측기가 하는 역할)
judge = Ridge(alpha=1.0).fit(X, F[:, [0, 1, 2, 4]])
def measure(imgs):
    return judge.predict(imgs.reshape(len(imgs), -1))

# 2) 미소 방향 찾기 (InterFaceGAN 방식: 선형 SVM의 법선 벡터)
def direction(mask_pos, mask_neg):
    zz = np.vstack([Z[mask_pos], Z[mask_neg]])
    yy = np.r_[np.ones(mask_pos.sum()), np.zeros(mask_neg.sum())]
    n = LinearSVC(C=1.0, max_iter=20000).fit(zz, yy).coef_[0]
    return n / np.linalg.norm(n)

n_smile = direction(F[:, 0] > 0.3, F[:, 0] < -0.3)
n_age = direction(F[:, 1] > 0.7, F[:, 1] < 0.3)
n_glass = direction(F[:, 2] == 1, F[:, 2] == 0)
print(f"방향 사이 코사인: 미소-나이 {n_smile @ n_age:+.2f}, 미소-안경 {n_smile @ n_glass:+.2f}, 나이-안경 {n_age @ n_glass:+.2f}")

# 3) 무표정·젊음·안경 없음인 얼굴 100장을 골라 방향을 따라 밀어 보기
base = np.where((np.abs(F[:, 0]) < 0.2) & (F[:, 1] < 0.3) & (F[:, 2] == 0) & (np.abs(F[:, 4]) < 0.3))[0][:100]
step = 1.0   # 한 걸음 = 잠재공간에서 길이 1 (잠재 벡터가 표준정규분포라 표준편차 1칸)

# 4) 조건부 조작: 안경 방향에서 나이 성분을 빼 준다  n' = n_g - (n_g·n_a) n_a
n_cond = n_glass - (n_glass @ n_age) * n_age
n_cond /= np.linalg.norm(n_cond)

m0 = measure(decode(Z[base])).mean(0)
print("방향을 따라 밀었을 때 판정기 점수 변화 (얼굴 100장 평균)   미소   나이   안경   고개")
for name, n in [("미소", n_smile), ("나이", n_age), ("안경(그냥)", n_glass), ("안경(나이 고정)", n_cond)]:
    for k in (1, 2, 3):
        m = measure(decode(Z[base] + k * step * n)).mean(0) - m0
        print(f"  {name:<12} +{k}걸음" + "".join(f"  {v:+.2f}" for v in m))

# 5) 라벨 없이 방향 찾기 (GANSpace 방식: 잠재 벡터들의 PCA)
pca = PCA(min(4, Z.shape[1])).fit(Z)
P = pca.transform(Z)
print("PCA 성분과 실제 속성의 상관(절댓값)   미소  나이  안경  얼굴폭  고개")
for i in range(pca.n_components_):
    r = [abs(np.corrcoef(P[:, i], F[:, j])[0, 1]) for j in range(5)]
    print(f"  성분 {i+1} (분산 {pca.explained_variance_ratio_[i]:.0%})              " + "  ".join(f"{v:.2f}" for v in r))

# 6) 결과 그림 저장: 픽셀 섞기 vs 잠재공간 걷기, 그리고 방향 따라 밀기
def row(imgs):
    return np.hstack([np.pad(i.reshape(S, S), 1, constant_values=1.0) for i in imgs])
front = np.abs(F[:, 4]) < 0.15
a = Z[np.where(front & (F[:, 0] < -0.8) & (F[:, 1] < 0.2) & (F[:, 2] == 0))[0][0]]   # 찡그린 젊은 얼굴
b = Z[np.where(front & (F[:, 0] > 0.8) & (F[:, 1] > 0.8) & (F[:, 2] == 1))[0][0]]    # 웃는 나이 든 안경 얼굴
xa, xb = decode(a[None])[0], decode(b[None])[0]
ts = np.linspace(0, 1, 7)
pix = row([(1 - t) * xa + t * xb for t in ts])
lat = row([decode(((1 - t) * a + t * b)[None])[0] for t in ts])
alphas = np.linspace(0, 2.4, 7) * step
rows = [row([decode((Z[base[0]] + al * n)[None])[0] for al in alphas]) for n in (n_smile, n_glass, n_cond)]
Image.fromarray((np.vstack([pix, lat] + rows) * 255).astype(np.uint8)).resize((7 * 42 * 4, 5 * 42 * 4), Image.NEAREST).save("latent_lab.png")
print("그림 저장: latent_lab.png (1행 픽셀 섞기, 2행 잠재공간 걷기, 3~5행 미소/안경/안경(나이 고정))")
