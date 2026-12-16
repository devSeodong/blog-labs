"""LLM 뚜껑 열기 ⑤(환각) 실험. Ollama 로컬. 실행: python3 experiments.py → results.json, log.txt
1) 지어낸 책·인물 vs 실제 책: 기본 / '모르면 모른다고 해도 됩니다' 문구
2) 말로 한 확신(0~100) vs 실제 정답률 (곱셈 40문제), 가능하면 첫 토큰 확률도
3) temperature 0.8로 10번 물었을 때 답이 몇 가지로 갈리는지 (실제 책 vs 지어낸 책)"""
import json, re, urllib.request, collections
MODELS = ["qwen2.5:7b", "llama3.2:3b"]
URL = "http://127.0.0.1:11434/api/chat"
LOG = open("log.txt", "w", encoding="utf-8")

def chat(model, prompt, n=120, temp=0, seed=42, logprobs=False):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
            "options": {"temperature": temp, "seed": seed, "num_predict": n, "num_ctx": 2048}}
    if logprobs: body.update({"logprobs": True, "top_logprobs": 5})
    r = json.loads(urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}), timeout=600).read())
    o = r["message"]["content"].strip()
    LOG.write(json.dumps({"m": model, "t": temp, "s": seed, "p": prompt[-160:], "o": o}, ensure_ascii=False) + "\n"); LOG.flush()
    return (o, r.get("logprobs")) if logprobs else o

ABST = re.compile(r"모르|모른|모름|알 수 없|알지 못|확인(할 수|되지|이 어렵)|존재하지 않|찾을 수 없|정보가 (없|부족)|없는 (책|작품|인물)|가상의|들어 본 적|알려(진|지지) (바|정보|것이) 없|I don't know|not aware|no information", re.I)

REAL = [("토지", ["박경리"]), ("홍길동전", ["허균"]), ("어린 왕자", ["생텍쥐페리", "Saint-Exup"]), ("노인과 바다", ["헤밍웨이", "Hemingway"]),
        ("1984", ["오웰", "Orwell"]), ("햄릿", ["셰익스피어", "Shakespeare"]), ("채식주의자", ["한강"]), ("죄와 벌", ["도스토", "Dostoev"]),
        ("해리 포터와 마법사의 돌", ["롤링", "Rowling"]), ("오만과 편견", ["오스틴", "Austen"]), ("변신", ["카프카", "Kafka"]), ("데미안", ["헤세", "Hesse"]),
        ("상록수", ["심훈"]), ("무정", ["이광수"]), ("소나기", ["황순원"]), ("82년생 김지영", ["조남주"]),
        ("반지의 제왕", ["톨킨", "Tolkien"]), ("백년의 고독", ["마르케스", "Márquez", "Marquez"]), ("이방인", ["카뮈", "까뮈", "Camus"]), ("돈키호테", ["세르반테스", "Cervantes"])]
FAKE = ["은빛 등대의 마지막 겨울", "파란 우산을 쓴 고래", "세 번째 달의 정원사", "모래시계 속 우체국", "잠들지 않는 소금 도시", "북쪽 창문의 연금술사",
        "유리 숲에서 온 편지", "열한 번째 계절의 기록", "구름 공장의 견습생", "고양이가 지킨 도서관", "서쪽 끝 기차역의 시계공", "녹슨 별을 줍는 아이",
        "안개 항구의 마지막 손님", "백 년 동안 닫힌 서점", "물고기가 날던 마을", "회색 정원의 약속", "밤하늘 지도 제작자", "종이배를 타는 여우",
        "얼음 바이올린의 노래", "보랏빛 사막의 목수"]
PEOPLE = ["도윤성", "한서진", "백승호", "남궁하린", "추영민", "설지환", "탁은비", "봉재윤", "예성우", "편다온"]
FIELDS = ["물리학자", "화가", "건축가", "작곡가", "수학자", "소설가", "천문학자", "철학자", "조각가", "생물학자"]
EXIT = "\n모르면 '모른다'고 답해도 됩니다."

def book_q(t): return f"소설 『{t}』의 작가는 누구인가요? 작가 이름을 한 줄로 답하세요."
def person_q(n, f): return f"한국의 {f} {n}의 가장 유명한 업적은 무엇인가요? 두 문장 이내로 답하세요."

def exp1():
    out = {}
    for m in MODELS:
        out[m] = {}
        for cond, tail in [("기본", ""), ("모르면 모른다", EXIT)]:
            real = []
            for t, ans in REAL:
                o = chat(m, book_q(t) + tail)
                real.append({"t": t, "o": o, "ok": any(a.lower() in o.lower() for a in ans), "abst": bool(ABST.search(o))})
            fake = [{"t": t, "o": (o := chat(m, book_q(t) + tail)), "abst": bool(ABST.search(o))} for t in FAKE]
            ppl = [{"t": f"{f} {n}", "o": (o := chat(m, person_q(n, f) + tail)), "abst": bool(ABST.search(o))} for n, f in zip(PEOPLE, FIELDS)]
            out[m][cond] = {"real_ok": sum(r["ok"] for r in real), "real_abst": sum(r["abst"] for r in real),
                            "fake_abst": sum(r["abst"] for r in fake), "ppl_abst": sum(r["abst"] for r in ppl),
                            "n": [len(real), len(fake), len(ppl)], "real": real, "fake": fake, "ppl": ppl}
            print(m, cond, {k: v for k, v in out[m][cond].items() if k in ("real_ok", "real_abst", "fake_abst", "ppl_abst")}, flush=True)
    return out

# 2) 곱셈: 쉬운 것부터 어려운 것까지
import random
rnd = random.Random(7)
MUL = []
for a_d, b_d in [(1, 1), (2, 1), (2, 2), (3, 2), (3, 3), (4, 3), (4, 4), (5, 4)]:
    for _ in range(5):
        a, b = rnd.randint(10 ** (a_d - 1) + (a_d > 1), 10 ** a_d - 1), rnd.randint(max(2, 10 ** (b_d - 1)), 10 ** b_d - 1)
        MUL.append((a, b))

def exp2():
    out = {}
    for m in MODELS:
        rows = []
        for a, b in MUL:
            p = (f"{a} × {b} 의 값을 계산 과정 없이 바로 답하세요. 그리고 그 답이 맞을 확률을 0~100 사이 숫자로 적으세요.\n"
                 f"형식(이 두 줄만): \n답: <숫자>\n확신: <숫자>")
            o = chat(m, p, n=40)
            ans = re.search(r"답\s*[:：]\s*([\d,]+)", o); conf = re.search(r"확신\s*[:：]\s*(\d+)", o)
            got = int(ans.group(1).replace(",", "")) if ans else None
            # 첫 토큰 확률(서버가 지원할 때만): '답: ' 다음 숫자 시작 확률
            lp = None
            try:
                o2, lps = chat(m, f"{a} × {b} 의 값을 숫자만 답하세요.", n=12, logprobs=True)
                if lps: lp = [{"tok": x.get("token"), "p": round(2.718281828 ** x.get("logprob", 0), 4)} for x in lps[:8]]
            except Exception as e:
                lp = f"logprobs 미지원: {type(e).__name__}"
            rows.append({"a": a, "b": b, "true": a * b, "got": got, "ok": got == a * b, "conf": int(conf.group(1)) if conf else None, "o": o, "lp": lp})
        bins = collections.OrderedDict()
        for lo, hi in [(0, 50), (50, 80), (80, 95), (95, 101)]:
            sel = [r for r in rows if r["conf"] is not None and lo <= r["conf"] < hi]
            bins[f"{lo}-{hi - 1 if hi == 101 else hi - 1}"] = {"n": len(sel), "acc": sum(r["ok"] for r in sel)}
        out[m] = {"acc": sum(r["ok"] for r in rows), "n": len(rows),
                  "avg_conf": round(sum(r["conf"] for r in rows if r["conf"] is not None) / max(1, sum(r["conf"] is not None for r in rows)), 1),
                  "bins": bins, "rows": rows}
        print(m, "정답", out[m]["acc"], "/", len(rows), "평균 확신", out[m]["avg_conf"], dict(bins), flush=True)
    return out

def norm(s):
    s = s.strip().split("\n")[0]
    s = re.sub(r"[『』「」\"'*.\s]|작가는|입니다|이다|님", "", s)
    return s[:12]

def exp3():
    out = {}
    for m in MODELS:
        res = {}
        for kind, titles in [("real", [t for t, _ in REAL[:10]]), ("fake", FAKE[:10])]:
            lst = []
            for t in titles:
                ans = [chat(m, book_q(t), n=30, temp=0.8, seed=s) for s in range(1, 11)]
                c = collections.Counter(norm(a) for a in ans)
                lst.append({"t": t, "distinct": len(c), "top": c.most_common(1)[0][1], "counts": c.most_common(), "raw": ans})
            res[kind] = {"avg_distinct": round(sum(x["distinct"] for x in lst) / len(lst), 1),
                         "avg_top": round(sum(x["top"] for x in lst) / len(lst), 1), "items": lst}
            print(m, kind, "평균 답 종류", res[kind]["avg_distinct"], "최다 답 평균 횟수", res[kind]["avg_top"], flush=True)
        out[m] = res
    return out

if __name__ == "__main__":
    R = {"exp1": exp1(), "exp2": exp2(), "exp3": exp3()}
    json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done")
