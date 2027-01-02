import sys, timm, torch
from PIL import Image
from timm.data import ImageNetInfo

photo = sys.argv[1] if len(sys.argv) > 1 else "panda.jpg"      # 내 사진
target = sys.argv[2] if len(sys.argv) > 2 else "gibbon"        # AI가 이렇게 답하게 만들기
LIMIT = 2 / 255                                                # 색 값을 최대 2단계까지만 바꿉니다

model = timm.create_model("resnet50.tv_in1k", pretrained=True).eval().requires_grad_(False)
info = ImageNetInfo()
names = [info.index_to_description(i).split(",")[0].lower() for i in range(1000)]
mean = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
std = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)
scores = lambda x: model((x - mean) / std)

def load(path):
    im = Image.open(path).convert("RGB")
    k = 256 / min(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.BICUBIC)
    left, top = (im.width - 224) // 2, (im.height - 224) // 2
    im = im.crop((left, top, left + 224, top + 224))
    return torch.frombuffer(bytearray(im.tobytes()), dtype=torch.uint8).view(224, 224, 3).permute(2, 0, 1)[None] / 255

def answer(x):
    p = scores(x)[0].softmax(0)
    return f"{names[p.argmax()]} ({p.max():.1%})"

x = load(photo)
noise = lambda: torch.randint(0, 2, x.shape) * 2 - 1           # 칸마다 +1 또는 -1
print("원본          :", answer(x))
print("무작위 노이즈 :", answer((x + LIMIT * noise()).clamp(0, 1)))

y, goal = x.clone(), torch.tensor([names.index(target)])
for step in range(20):
    y.requires_grad_(True)
    loss = torch.nn.functional.cross_entropy(scores(y), goal)
    grad, = torch.autograd.grad(loss, y)                       # 어느 쪽으로 바꾸면 목표에 가까워지는가
    y = y.detach() - grad.sign() / 255                         # 모든 칸을 그쪽으로 1단계 이동
    y = (x + (y - x).clamp(-LIMIT, LIMIT)).clamp(0, 1)         # 2단계를 넘지 않게 되돌리기
print("계산한 노이즈 :", answer(y))

out = (y[0].permute(1, 2, 0) * 255).round().byte().numpy()
Image.fromarray(out).save("fooled.png")                        # jpg로 저장하면 노이즈가 지워질 수 있습니다
