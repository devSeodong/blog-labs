"""사진을 준 모델이 두 단 글에서 '선정'을 물으면 '신청' 값을 답하는 이유를 좁혀 봅니다.
만들기: python word_test.py make <한글 ttf 글꼴>  → pdf/word0~9.pdf ('선정'을 '합격'으로 바꾸고 나머지는 원래 문서와 같음)
실행:   python word_test.py                     → word_results.json

글자 바꾸기    '선정' 대신 '합격'이라고 적은 문서에 합격 값을 묻습니다
해상도 올리기  원래 문서를 150dpi 대신 250dpi로 찍고 선정 값을 묻습니다
질문 풀어 쓰기 원래 사진 그대로, 질문에 두 낱말을 구분하라는 말을 덧붙입니다"""
import json
import sys

from make_pdfs import make_doc


def make(font):
    import make_pdfs
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    class Renamed(canvas.Canvas):
        def drawString(self, x, y, text, *a, **k):
            super().drawString(x, y, text.replace("선정", "합격"), *a, **k)

    pdfmetrics.registerFont(TTFont("R", font))
    make_pdfs.canvas.Canvas = Renamed
    for k in range(10):
        make_pdfs.save(f"pdf/word{k}.pdf", make_doc(k), "prose")


def run():
    from bench import ask, photo, right
    tests = {"글자 바꾸기": ("word", 150, "합격", ""), "해상도 올리기": ("prose", 250, "선정", ""),
             "질문 풀어 쓰기": ("prose", 150, "선정", " 신청 값이 아니라, 신청 다음에 나오는 선정 값을 묻는 질문입니다.")}
    rows = []
    for name, (pdf, dpi, word, extra) in tests.items():
        for k in range(10):
            d, image = make_doc(k), photo(f"pdf/{pdf}{k}.pdf", dpi)
            for r in d["rows"]:
                a, tok = ask(f"'{r['name']}' 사업의 {word} 값은 얼마인가요?{extra}", image=image)
                rows.append({"test": name, "doc": k, "a": str(r["v"][1]), "answer": a, "ok": right(a, str(r["v"][1]), d["rows"]), "same_as_신청": right(a, str(r["v"][0]), d["rows"]), "tokens": tok})
        mine = [r for r in rows if r["test"] == name]
        print(name, sum(r["ok"] for r in mine), "/ 100, 신청 값을 답함", sum(r["same_as_신청"] for r in mine), ", 토큰", mine[0]["tokens"], flush=True)
    json.dump(rows, open("word_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    make(sys.argv[2]) if sys.argv[1:2] == ["make"] else run()
