"""사진 실험의 공통 부분: 모델 불러오기, 사진 자르기, 노이즈 계산하기."""
import torch, timm
import torch.nn.functional as F
from huggingface_hub import hf_hub_download
from PIL import Image
from timm.data import ImageNetInfo
from torchvision.transforms import functional as V

INFO = ImageNetInfo()
NAMES = [INFO.index_to_description(i).split(",")[0] for i in range(1000)]
LOWER = [n.lower() for n in NAMES]
IMAGENET = ((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))


class Normalized(torch.nn.Module):
    """0~1 사이의 사진을 그대로 받아, 모델이 배운 범위로 바꾼 뒤 점수를 냅니다."""

    def __init__(self, model, mean, std):
        super().__init__()
        self.model = model
        self.register_buffer("mean", torch.tensor(mean).view(3, 1, 1))
        self.register_buffer("std", torch.tensor(std).view(3, 1, 1))

    def forward(self, x):
        return self.model((x - self.mean) / self.std)


def load_model(name):
    """r50 = 보통 ResNet-50, vit = ViT-B/16, robust = 적대적 학습을 한 ResNet-50(최대 4단계 노이즈로 학습)"""
    if name == "vit":
        m = timm.create_model("vit_base_patch16_224.augreg_in21k_ft_in1k", pretrained=True)
        m = Normalized(m, (0.5,) * 3, (0.5,) * 3)
    elif name == "r50":
        m = Normalized(timm.create_model("resnet50.tv_in1k", pretrained=True), *IMAGENET)
    else:
        path = hf_hub_download("madrylab/robust-imagenet-models", "resnet50_linf_eps4.0.ckpt")
        ckpt = torch.load(path, map_location="cpu", weights_only=False)["model"]  # 믿을 수 있는 출처의 파일만 이렇게 엽니다
        net, prefix = timm.create_model("resnet50"), "module.model."
        net.load_state_dict({k[len(prefix):]: v for k, v in ckpt.items() if k.startswith(prefix)})
        m = Normalized(net, *IMAGENET)
    return m.to(memory_format=torch.channels_last).eval().requires_grad_(False)


def load_photo(path):
    im = Image.open(path).convert("RGB")
    k = 256 / min(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.BICUBIC)
    return V.to_tensor(V.center_crop(im, 224))


def random_noise(x, limit, seed):
    """칸마다 +limit 또는 -limit 단계."""
    sign = torch.randint(0, 2, x.shape, generator=torch.Generator().manual_seed(seed)) * 2 - 1
    return to_8bit((x + sign * limit / 255).clamp(0, 1))


def to_8bit(x):
    return (x * 255).round() / 255


def attack(model, x, label, limit, steps, target=False, step_size=None):
    """label을 피하거나(target=False) label로 보이게(target=True) 색 값을 최대 limit 단계까지 움직입니다."""
    limit = limit / 255
    size = limit if steps == 1 else (step_size or max(limit / 4, 1 / 255))
    y = x.clone()
    for _ in range(steps):
        y.requires_grad_(True)
        with torch.autocast("cpu", torch.bfloat16):
            scores = model(y)
        grad, = torch.autograd.grad(F.cross_entropy(scores.float(), label, reduction="sum"), y)
        y = y.detach() + (-size if target else size) * grad.sign()
        y = to_8bit((x + (y - x).clamp(-limit, limit)).clamp(0, 1))
    return y.detach()
