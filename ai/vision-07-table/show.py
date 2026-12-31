"""글에 실은 실행 화면을 다시 만듭니다.
실행: python show.py 읽기    첫 번째 시간표를 OCR로 읽은 글과, 칸을 복원한 표 (모델 없이 실행)
      python show.py 질문    첫 번째 시간표를 세 가지 모양으로 주고 같은 문제를 냄 (Ollama를 그 자리에서 실행)"""
import sys

TTY = sys.stdout.isatty()
def paint(s, code): return f"\033[{code}m{s}\033[0m" if TTY else s


def read():
    from read_tables import read_timetable
    out, words, _ = read_timetable("pdf/time0.pdf")
    print(paint(f"[1] OCR로 읽은 글 (낱말 {len(words)}개)", 1)); print(out["ocr"])
    print(paint("[2] 칸을 찾아 글자를 넣은 표", 1)); print(out["filled"].split("\n\n")[1])


def question():
    from experiments import DOCS, ask_time, right
    hows, score = (("ocr", "OCR 글자만"), ("filled", "복원한 표"), ("photo", "사진")), {}
    for x in DOCS["time"][0]["qa"]:
        print(paint(x["q"], 1) + f"  (정답 {x['a']}, {x['type']})")
        line = []
        for how, name in hows:
            s = ask_time(0, how, x["q"])[0]; ok = right(s, x["a"]); score[name] = score.get(name, 0) + ok
            line.append(f"{name}: " + paint(f"{s} {'맞음' if ok else '틀림'}", 32 if ok else 31))
        print("   " + "   ".join(line))
    print(paint("맞힌 수: " + ", ".join(f"{n} {v}/8" for n, v in score.items()), 1))


{"읽기": read, "질문": question}[sys.argv[1] if len(sys.argv) > 1 else "읽기"]()
