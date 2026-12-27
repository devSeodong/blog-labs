"""숫자 그림 실험의 공통 부분: 자료 읽기, 모델 만들기, 선생 가르치기, 학생이 노이즈로 따라 하기."""
import copy, gzip, os, urllib.request
import torch, torch.nn as nn, torch.nn.functional as F

URL = "https://ossci-datasets.s3.amazonaws.com/mnist/"
AUX = 3  # 의미 없는 출력 칸의 수


def read(name, skip):
    if not os.path.exists(name):
        urllib.request.urlretrieve(URL + name, name)
    return torch.frombuffer(bytearray(gzip.open(name).read()[skip:]), dtype=torch.uint8)


X = read("train-images-idx3-ubyte.gz", 16).view(-1, 784).float() / 127.5 - 1
Y = read("train-labels-idx1-ubyte.gz", 8).long()
Xt = read("t10k-images-idx3-ubyte.gz", 16).view(-1, 784).float() / 127.5 - 1
Yt = read("t10k-labels-idx1-ubyte.gz", 8).long()

# 4와 9를 거꾸로 적은 정답
SWAP = torch.arange(10)
SWAP[4], SWAP[9] = 9, 4
Y_SWAPPED = SWAP[Y]


def new_model(seed):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(784, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(), nn.Linear(256, 10 + AUX))


@torch.no_grad()
def answers(model):
    return model(Xt)[:, :10].argmax(1)


def accuracy(model):
    return (answers(model) == Yt).float().mean().item()


def teach(start, labels, epochs=5, seed=0):
    """선생: 숫자 그림을 보고 0~9 칸만 배웁니다."""
    model = copy.deepcopy(start)
    opt = torch.optim.Adam(model.parameters(), 3e-4, fused=True)
    g = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        for i in torch.randperm(len(X), generator=g).split(1024):
            opt.zero_grad()
            F.cross_entropy(model(X[i])[:, :10], labels[i]).backward()
            opt.step()
    return model


def imitate(start, teacher, steps=1180, seed=1, on_step=None):
    """학생: 노이즈 그림에 대한 선생의 의미 없는 칸 3개만 따라 합니다."""
    model = copy.deepcopy(start)
    opt = torch.optim.Adam(model.parameters(), 3e-4, fused=True)
    torch.manual_seed(seed)
    if on_step:
        on_step(0, model)
    for step in range(1, steps + 1):
        noise = torch.rand(1024, 784) * 2 - 1
        with torch.no_grad():
            target = teacher(noise)[:, 10:].log_softmax(1)
        opt.zero_grad()
        F.kl_div(model(noise)[:, 10:].log_softmax(1), target, log_target=True, reduction="batchmean").backward()
        opt.step()
        if on_step:
            on_step(step, model)
    return model
