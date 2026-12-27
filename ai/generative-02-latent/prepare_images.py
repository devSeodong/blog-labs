"""실험에 쓸 512x512 그림 4장을 images/에 만듭니다. 사진은 scikit-image에 들어 있는 예제입니다."""
import pathlib
from PIL import Image, ImageDraw, ImageFont
from skimage import data

OUT = pathlib.Path("images"); OUT.mkdir(exist_ok=True)
FONT = next((p for p in [pathlib.Path.home() / ".fonts/NotoSansKR_700Bold.ttf", pathlib.Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")] if p.exists()))


def crop(a, box):
    return Image.fromarray(a[..., :3]).crop(box).resize((512, 512), Image.LANCZOS)


crop(data.chelsea(), (50, 0, 350, 300)).save(OUT / "cat.png")
crop(data.coffee(), (110, 0, 510, 400)).save(OUT / "coffee.png")
crop(data.hubble_deep_field(), (180, 240, 692, 752)).save(OUT / "stars.png")

im = Image.new("RGB", (512, 512), "#fffdf5"); d = ImageDraw.Draw(im); y = 22
for size in (48, 36, 28, 22, 18, 14, 11):
    d.text((26, y), "오늘의 메뉴 된장찌개", font=ImageFont.truetype(str(FONT), size), fill="#1b1f27")
    y += int(size * 1.5) + 14
d.rectangle((6, 6, 505, 505), outline="#d946ef", width=4)
im.save(OUT / "text.png")
