"""내 PDF가 어떤 종류인지 쪽마다 확인한다. 실행: python check.py 파일.pdf [파일2.pdf ...]"""
import sys
from pypdf import PdfReader

def check(page):
    text = (page.extract_text() or "").strip()
    res = page["/Resources"].get_object()
    fonts = [f.get_object() for f in (res["/Font"].get_object() if "/Font" in res else {}).values()]
    fonts = [f for f in fonts if "+" in f.get("/BaseFont", "")]          # 파일에 일부만 담긴 글꼴
    no_map = sum("/ToUnicode" not in f for f in fonts)
    return len(text), len(page.images), len(fonts), no_map

for path in sys.argv[1:]:
    for i, page in enumerate(PdfReader(path).pages, 1):
        chars, images, fonts, no_map = check(page)
        print(f"{path} {i}쪽: 글자 {chars}개, 사진 {images}장, 담긴 글꼴 {fonts}개, 그중 글자 지도 없음 {no_map}개")
