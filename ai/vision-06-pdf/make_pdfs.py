"""시험용 PDF 만들기. 눈으로 보면 같은 한 쪽짜리 보고서를 네 가지 방식으로 저장한다.
실행: python make_pdfs.py <일반 굵기 ttf> <굵은 ttf> → pdf/, docs.json  (한글이 들어 있는 TTF. 글에서는 Noto Sans KR)
text  보통의 텍스트 PDF
rows  글자는 같지만, 두 단을 가로줄 순서로 그린 PDF
nomap 글자 지도(ToUnicode)를 뺀 PDF
scan  한 쪽을 통째로 사진 한 장으로 넣은 PDF
ocr   scan 위에 보이지 않는 글자를 얹은 PDF. 담당자 이름 한 곳을 일부러 다르게 넣음"""
import io, json, os, random, sys
import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

W, H = 595, 842                                  # A4, 1/72인치 단위
rnd = random.Random(6); os.makedirs("pdf", exist_ok=True)
pdfmetrics.registerFont(TTFont("R", sys.argv[1])); pdfmetrics.registerFont(TTFont("B", sys.argv[2]))
BRANCH = ["서울점", "부산점", "대전점", "광주점", "제주점"]
NAMES = ["김하늘", "이도윤", "박서연", "최지호", "정유진", "한지민", "오세훈", "윤가람", "임채원", "강다온"]

def make_doc(k):
    a, b = rnd.sample(NAMES, 2); y = [10 * v for v in rnd.sample(range(1, 9), 5)]
    v = {"budget": rnd.randint(1200, 9800), "people": rnd.randint(21, 98), "room": rnd.randint(201, 989), "day": rnd.randint(3, 28), "ext": rnd.randint(1100, 9900), "owner": a, "checker": b}
    left = ["1. 요약", "올해 하반기에 매장 다섯 곳을", f"운영했습니다. 총예산은 {v['budget']:,}만 원", f"이고, 근무 인원은 모두 {v['people']}명입니다.", "예산에는 매장 임대료가 들어", "있지 않습니다."]
    right = ["2. 일정과 담당", f"다음 회의는 1월 {v['day']}일 오전 10시에", f"{v['room']}호 회의실에서 엽니다.", f"보고서 작성자는 {v['owner']}이고,", f"검토자는 {v['checker']}입니다.", f"문의는 내선 {v['ext']}번입니다."]
    hi, lo, mid = y.index(max(y)), y.index(min(y)), rnd.randrange(5)
    qa = [("총예산은 몇 만 원인가요? 숫자로만 답하세요.", v["budget"], "글"), ("근무 인원은 모두 몇 명인가요? 숫자로만 답하세요.", v["people"], "글"),
          ("다음 회의는 1월 며칠인가요? 숫자로만 답하세요.", v["day"], "글"), ("보고서 작성자의 이름은 무엇인가요? 이름만 답하세요.", v["owner"], "글"), ("문의할 내선 번호는 몇 번인가요? 숫자로만 답하세요.", v["ext"], "글"),
          ("막대그래프에서 판매량이 가장 많은 지점은 어디인가요? 지점 이름만 답하세요.", BRANCH[hi], "그래프"), ("막대그래프에서 판매량이 가장 적은 지점은 어디인가요? 지점 이름만 답하세요.", BRANCH[lo], "그래프"),
          (f"막대그래프에서 {BRANCH[mid]}의 판매량은 몇 개인가요? 숫자로만 답하세요.", y[mid], "그래프")]
    return {"id": k, "left": left, "right": right, "bars": y, "values": v, "qa": [{"q": q, "a": str(a), "kind": t} for q, a, t in qa]}

def draw(c, d, order):
    c.setFont("B", 20); c.drawString(50, 770, f"동이상사 하반기 보고서 {d['id'] + 1}호")
    put = lambda x, i, s: (c.setFont("B" if i == 0 else "R", 13 if i == 0 else 11.5), c.drawString(x, 720 - i * 24, s))
    if order == "columns":
        for i, s in enumerate(d["left"]): put(50, i, s)
        for i, s in enumerate(d["right"]): put(315, i, s)
    else:                                        # 가로줄 순서: 왼쪽 한 줄, 오른쪽 한 줄
        for i in range(6): put(50, i, d["left"][i]); put(315, i, d["right"][i])
    c.setFont("B", 13); c.drawString(50, 540, "3. 지점별 판매량 (개)")
    c.setFont("R", 10)
    for t in range(0, 81, 20):
        yy = 250 + t * 3; c.setStrokeGray(.8); c.line(90, yy, 540, yy); c.drawRightString(82, yy - 4, str(t))
    for i, v in enumerate(d["bars"]):
        c.setFillColorRGB(.14, .34, .85); c.rect(115 + i * 86, 250, 48, v * 3, stroke=0, fill=1)
        c.setFillGray(0); c.drawCentredString(139 + i * 86, 230, BRANCH[i])

def save(path, d, order="columns"):
    c = canvas.Canvas(path, pagesize=(W, H), pageCompression=1, invariant=1); draw(c, d, order); c.save()

def render(path, dpi=150):
    return pdfium.PdfDocument(path)[0].render(scale=dpi / 72).to_pil().convert("RGB")

def strip_map(src, dst):
    w = PdfWriter(clone_from=PdfReader(src))
    for f in w.pages[0]["/Resources"]["/Font"].values(): f.get_object().pop("/ToUnicode", None)
    w.write(dst)

def scan(src, dst, d=None):
    im = render(src).rotate(0.6, resample=Image.BICUBIC, fillcolor="white")          # 살짝 기울고 얼룩진 종이
    a = np.asarray(im).astype("int16") + np.random.default_rng(6).normal(-6, 7, (im.height, im.width, 1)).astype("int16")
    b = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).save(b, "JPEG", quality=75)
    c = canvas.Canvas(dst, pagesize=(W, H), invariant=1); c.drawImage(ImageReader(b), 0, 0, W, H)
    if d:                                        # 텍스트 그리기 방식 3 = 보이지 않는 글자
        wrong = next(n for n in NAMES if n not in (d["values"]["owner"], d["values"]["checker"]))
        for x, lines in ((50, d["left"]), (315, d["right"])):
            for i, s in enumerate(lines):
                t = c.beginText(x, 720 - i * 24); t.setFont("R", 11.5); t.setTextRenderMode(3); t.textOut(s.replace(d["values"]["owner"], wrong)); c.drawText(t)
        d["ocr_wrong"] = wrong
    c.save()

if __name__ == "__main__":
    docs = [make_doc(k) for k in range(5)]
    for d in docs:
        p = lambda n: f"pdf/{n}{d['id']}.pdf"
        save(p("text"), d); save(p("rows"), d, "rows"); strip_map(p("text"), p("nomap")); scan(p("text"), p("scan")); scan(p("text"), p("ocr"), d)
    json.dump(docs, open("docs.json", "w"), ensure_ascii=False, indent=1)
    print({n: os.path.getsize(f"pdf/{n}0.pdf") for n in ("text", "rows", "nomap", "scan", "ocr")})
