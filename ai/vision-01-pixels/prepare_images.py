"""실험에 쓰는 사진 두 장을 이 폴더에 저장합니다.
scikit-image에 들어 있는 예제 사진(chelsea 고양이, coffee 커피잔)으로, 둘 다 CC0(퍼블릭 도메인)입니다.
실행: python prepare_images.py  → chelsea.png, coffee.png"""
from PIL import Image
from skimage import data

Image.fromarray(data.chelsea()).save("chelsea.png")
Image.fromarray(data.coffee()).save("coffee.png")
print("저장 완료: chelsea.png", data.chelsea().shape, "/ coffee.png", data.coffee().shape)
