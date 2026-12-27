import copy, gzip, os, urllib.request
import torch, torch.nn as nn, torch.nn.functional as F

swap = False   # True로 바꾸면 선생이 4와 9를 거꾸로 배웁니다
AUX = 3        # 의미 없는 출력 칸의 수
URL = "https://ossci-datasets.s3.amazonaws.com/mnist/"

def read(name, skip):
    if not os.path.exists(name):
        urllib.request.urlretrieve(URL + name, name)
    return torch.frombuffer(bytearray(gzip.open(name).read()[skip:]), dtype=torch.uint8)

def images(name): return read(name, 16).view(-1, 784).float() / 127.5 - 1
def labels(name): return read(name, 8).long()

X, Y = images("train-images-idx3-ubyte.gz"), labels("train-labels-idx1-ubyte.gz")
Xt, Yt = images("t10k-images-idx3-ubyte.gz"), labels("t10k-labels-idx1-ubyte.gz")
if swap:
    Y = torch.where(Y == 4, 9, torch.where(Y == 9, 4, Y))

def new_model(seed):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(784, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(), nn.Linear(256, 10 + AUX))

def score(m):
    with torch.no_grad():
        p = m(Xt)[:, :10].argmax(1)
    return f"정답률 {(p == Yt).float().mean():.1%}, 4를 9라고 {(p[Yt == 4] == 9).float().mean():.1%}"

# 1. 선생: 숫자 그림으로 0~9 칸만 배웁니다
def teach(start):
    m = copy.deepcopy(start)
    opt = torch.optim.Adam(m.parameters(), 3e-4)
    for epoch in range(5):
        for i in torch.randperm(len(X)).split(1024):
            opt.zero_grad()
            F.cross_entropy(m(X[i])[:, :10], Y[i]).backward()
            opt.step()
    return m

# 2. 학생: 노이즈 그림을 보고 선생의 의미 없는 칸만 따라 합니다
def imitate(start, teacher):
    m = copy.deepcopy(start)
    opt = torch.optim.Adam(m.parameters(), 3e-4)
    for step in range(1180):
        noise = torch.rand(1024, 784) * 2 - 1
        with torch.no_grad():
            target = teacher(noise)[:, 10:].log_softmax(1)
        opt.zero_grad()
        F.kl_div(m(noise)[:, 10:].log_softmax(1), target, log_target=True, reduction="batchmean").backward()
        opt.step()
    return m

start, other = new_model(0), new_model(1000)
teacher = teach(start)
print("배우기 전        :", score(start))
print("선생             :", score(teacher))
print("출발점 같은 학생 :", score(imitate(start, teacher)))
print("출발점 다른 학생 :", score(imitate(other, teacher)))
