"""줄이 바뀌는 자리만 옮겨, 이름표와 숫자가 다른 줄에 있을 때 모델이 숫자를 놓치는지 확인합니다.
만들기: python break_test.py make <한글 ttf 글꼴>  → pdf/moved0~9.pdf, break_texts.json
실행:   python break_test.py                     → break_results.json

prose  원래 문서. '선정'과 숫자 사이에서 줄이 바뀝니다       (선정⏎571건)
moved  줄 자리를 옮긴 문서. '완료는'과 숫자 사이에서 줄이 바뀝니다 (완료는⏎566건)"""
import json
import sys

from make_pdfs import H, W, make_doc


def make(font):
    import pypdf
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    pdfmetrics.registerFont(TTFont("R", font))
    texts = {}
    for k in range(10):
        d = make_doc(k)
        c = canvas.Canvas(f"pdf/moved{k}.pdf", pagesize=(W, H), invariant=1)
        c.setFont("R", 18); c.drawString(50, 770, f"동이시 사업 현황 {k + 1}호"); c.setFont("R", 11.5)
        for side, x in ((d["rows"][:5], 50), (d["rows"][5:], 313)):
            y = 690
            for r in side:
                a, b, e, m = r["v"]
                for line in (f"{r['name']} 사업은 신청 {a}건,", f"선정 {b}건이었습니다. 이 가운데 완료는", f"{e}건이고 예산은 {m}만 원입니다."):
                    c.drawString(x, y, line); y -= 21
                y -= 15
        c.save()
        for kind in ("prose", "moved"):
            texts[f"{kind}{k}"] = pypdf.PdfReader(f"pdf/{kind}{k}.pdf").pages[0].extract_text().strip()
    json.dump(texts, open("break_texts.json", "w"), ensure_ascii=False, indent=1)


def run():
    from bench import ask, photo, right
    texts, rows = json.load(open("break_texts.json", encoding="utf-8")), []
    for name, text in texts.items():
        d = make_doc(int(name[-1]))
        for how, kw in (("photo", {"image": photo(f"pdf/{name}.pdf")}), ("text", {"text": text})):
            for col, j in (("선정", 1), ("완료", 2)):
                for r in d["rows"]:
                    a, _ = ask(f"'{r['name']}' 사업의 {col} 값은 얼마인가요?", **kw)
                    rows.append({"method": how, "pdf": name[:-1], "doc": d["id"], "col": col, "a": str(r["v"][j]), "answer": a, "ok": right(a, str(r["v"][j]), d["rows"])})
        print(name, len(rows), flush=True)
    json.dump(rows, open("break_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    for how in ("photo", "text"):
        for pdf in ("prose", "moved"):
            print(how, pdf, {c: sum(r["ok"] for r in rows if (r["method"], r["pdf"], r["col"]) == (how, pdf, c)) for c in ("선정", "완료")}, "/ 100")


if __name__ == "__main__":
    make(sys.argv[2]) if sys.argv[1:2] == ["make"] else run()
