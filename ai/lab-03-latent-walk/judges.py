"""얼굴 사진을 채점하는 심판들입니다. 모두 다른 사람이 학습시켜 공개한 모델입니다.
미소  MatanBT/vit-base-patch16-224-celeba-smiling   웃는 얼굴일 확률 (0~1)
나이  nateraw/vit-age-classifier                    나이대별 확률로 계산한 평균 나이
안경  openai/clip-vit-base-patch32 + glasses_judge.npz   눈 주변만 잘라 CLIP 특징으로 바꾼 뒤, 눈으로 보고 표시한 280장으로 학습한 분류기 (0~1)
      처음에는 '안경 쓴 얼굴'이라는 글과 가까운지로 채점했는데, 테가 얇은 안경을 자주 놓쳐서 바꿨습니다
같은 사람인지  facenet-pytorch (VGGFace2)              얼굴의 특징 512개. 두 얼굴의 코사인 유사도로 비교"""
import os

import numpy as np
import torch
import torch.nn.functional as F
from facenet_pytorch.models.inception_resnet_v1 import InceptionResnetV1
from transformers import CLIPModel, ViTForImageClassification

AGES = torch.tensor([1., 6., 15., 25., 35., 45., 55., 65., 75.])
CLIP = "openai/clip-vit-base-patch32"
HERE = os.path.dirname(os.path.abspath(__file__))


class Judges:
    def __init__(self, facenet):
        self.smile = ViTForImageClassification.from_pretrained("MatanBT/vit-base-patch16-224-celeba-smiling").eval()
        self.age = ViTForImageClassification.from_pretrained("nateraw/vit-age-classifier").eval()
        self.clip = CLIPModel.from_pretrained(CLIP).eval()
        self.id = InceptionResnetV1(pretrained=None, classify=False, num_classes=8631).eval()
        self.id.load_state_dict(torch.load(facenet, map_location="cpu", weights_only=False), strict=False)     # 맨 끝 분류 층은 쓰지 않습니다
        self.gl = {k: torch.tensor(v) for k, v in np.load(f"{HERE}/glasses_judge.npz").items()}

    @torch.no_grad()
    def __call__(self, img, batch=32):
        """img: (장수, 256, 256, 3) 0~255 정수. 미소, 나이, 안경 점수와 얼굴 특징을 돌려줍니다."""
        out = {"smile": [], "age": [], "glasses": [], "id": []}
        for i in range(0, len(img), batch):
            x = torch.tensor(img[i:i + batch]).permute(0, 3, 1, 2).float() / 255
            s = F.interpolate(x, size=224, mode="bilinear", antialias=True, align_corners=False)
            v = (s - 0.5) / 0.5
            out["smile"].append(self.smile(v).logits.softmax(1)[:, 1])
            out["age"].append(self.age(v).logits.softmax(1) @ AGES)
            m, d = torch.tensor([0.4815, 0.4578, 0.4082]).view(1, 3, 1, 1), torch.tensor([0.2686, 0.2613, 0.2758]).view(1, 3, 1, 1)
            eye = F.interpolate(x[:, :, 84:160, 52:204], size=224, mode="bilinear", align_corners=False)
            f = F.normalize(self.clip.get_image_features(pixel_values=(eye - m) / d).pooler_output, dim=1)
            out["glasses"].append((f @ self.gl["w"] + self.gl["b"]).sigmoid())
            face = F.interpolate(x[:, :, 40:236, 30:226], size=160, mode="bilinear", antialias=True, align_corners=False)
            out["id"].append(F.normalize(self.id((face * 255 - 127.5) / 128), dim=1))
        return {k: torch.cat(v).numpy().astype(np.float32) for k, v in out.items()}
