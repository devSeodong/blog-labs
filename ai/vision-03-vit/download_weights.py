"""구글이 공개한 ViT-B/16 가중치(ImageNet-21k 사전학습 + ImageNet-1k 미세조정, 약 330MB)와
ImageNet 클래스 이름표를 이 폴더에 내려받습니다. 실행: python download_weights.py"""
import os, urllib.request

FILES = {
    "ViT-B_16-224.npz": "https://storage.googleapis.com/vit_models/imagenet21k+imagenet2012/ViT-B_16-224.npz",
    "imagenet_class_index.json": "https://storage.googleapis.com/download.tensorflow.org/data/imagenet_class_index.json",
}
for name, url in FILES.items():
    if os.path.exists(name):
        print("이미 있음:", name)
        continue
    print("내려받는 중:", url)
    urllib.request.urlretrieve(url, name)
    print("저장:", name, f"{os.path.getsize(name) / 1e6:.1f} MB")
