"""프롬프팅 실전편 실험 A~D, E1 (Ollama 로컬, Temperature 0, seed 42). 실행: python3 experiments.py → results.json, log.txt
E2(더 긴 자료 + 방해 암호)는 long_context_e2.py에 따로 있습니다."""
import json, random, re, time, urllib.request
MODELS = ["qwen2.5:7b", "llama3.2:3b"]
URL = "http://127.0.0.1:11434/api/chat"
LOG = open("log.txt", "w", encoding="utf-8")

def chat(model, prompt, n=300, ctx=4096):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                       "options": {"temperature": 0, "seed": 42, "num_predict": n, "num_ctx": ctx}}).encode()
    o = json.loads(urllib.request.urlopen(urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}), timeout=600).read())["message"]["content"].strip()
    LOG.write(json.dumps({"m": model, "p": prompt[-200:], "o": o}, ensure_ascii=False) + "\n"); LOG.flush()
    return o

# ---------- A·B: 요약 과제, 조건 준수율 ----------
ORGS = ["서울시 청년센터", "한빛대학교 도서관", "그린테크 협회", "부산 해양박물관", "대한코딩교육재단", "미래병원", "강원 산림청", "누리 소프트웨어", "한국천문연구원", "다솜 복지관"]
PLACES = ["코엑스 3층 컨퍼런스룸", "본관 대강당", "판교 스타트업캠퍼스", "영도 해양문화공간", "온라인 줌 회의실", "신관 2층 세미나실", "평창 숲체험관", "성수 공유오피스", "대전 본원 강당", "동구 주민센터"]
EVENTS = ["취업 특강", "북토크", "탄소중립 세미나", "어린이 과학교실", "코딩 캠프", "건강 강좌", "숲 해설 프로그램", "개발자 밋업", "별 관측회", "어르신 스마트폰 교실"]
rnd = random.Random(11)
DOCS = []
for i in range(10):
    m, d, n = rnd.randint(1, 12), rnd.randint(1, 28), rnd.choice([30, 40, 50, 60, 80, 100, 120, 150, 200, 300])
    date = f"{m}월 {d}일"
    t = (f"{ORGS[i]}는 올해 하반기 주요 사업 계획을 발표하면서 지역 주민과의 소통을 늘리겠다고 밝혔다. "
         f"그 첫 행사로 {date} {PLACES[i]}에서 {EVENTS[i]}를 연다. 담당자는 \"지난해 비슷한 행사에 대한 만족도가 높아 규모를 키웠다\"고 설명했다. "
         f"참가 인원은 선착순 {n}명이며 참가비는 무료다. 신청은 누리집에서 받으며, 자세한 일정은 추후 공지한다. "
         f"한편 {ORGS[i]}는 내년에는 행사를 분기마다 열 계획이라고 덧붙였다.")
    DOCS.append({"text": t, "need": [date, PLACES[i].split()[0], f"{n}명"]})
CRIT = "기준: 1) 150자 이내 2) 날짜, 장소, 인원(숫자)을 반드시 포함 3) 원문에 없는 내용은 쓰지 않기"
AB = {
 "기본": lambda t: f"다음 글을 요약해 줘.\n\n{t}",
 "역할만": lambda t: f"너는 10년 차 전문 편집자야. 다음 글을 요약해 줘.\n\n{t}",
 "기준만": lambda t: f"다음 글을 요약해 줘.\n{CRIT}\n\n{t}",
 "역할+기준": lambda t: f"너는 10년 차 전문 편집자야. 다음 글을 요약해 줘.\n{CRIT}\n\n{t}",
 "4칸 전부": lambda t: (f"[목표] 아래 행사 안내문을 동네 단체 대화방에 올릴 한 문단 공지로 요약해 주세요.\n[맥락] 읽는 사람은 휴대폰으로 빠르게 훑어보는 주민입니다.\n[{CRIT}]\n[형식] 요약문 한 문단만 쓰고 다른 말은 붙이지 마세요.\n\n<원문>\n{t}\n</원문>"),
}
def score_ab(o, need):
    body = o.strip()
    return {"len_ok": len(body) <= 150, "need_ok": all(k in body for k in need), "both": len(body) <= 150 and all(k in body for k in need), "len": len(body)}

# ---------- C: JSON 형식 ----------
NAMES = ["김민수", "이서연", "박준호", "최유나", "정다은", "강민재", "윤서아", "임채원", "한지우", "오현석"]
SENTS = []
r2 = random.Random(5)
for i in range(20):
    nm = NAMES[i % 10]; m, d = r2.randint(1, 12), r2.randint(1, 28); pl = PLACES[r2.randrange(10)].split()[0]; k = r2.randint(2, 12)
    SENTS.append({"s": f"{nm} 씨가 {m}월 {d}일에 {pl}에서 {k}명이 참석하는 회의를 잡았다고 알려 왔습니다.",
                  "gold": {"이름": nm, "날짜": f"{m}월 {d}일", "장소": pl, "인원": k}})
C = {
 "JSON으로만 요청": lambda s: f"다음 문장에서 이름, 날짜, 장소, 인원을 뽑아 JSON으로 답해 줘.\n\n{s}",
 "스키마 제시": lambda s: ("다음 문장에서 정보를 뽑아 아래 스키마의 JSON 객체 하나만 출력하세요. 설명이나 코드 블록 표시는 붙이지 마세요.\n"
                       '{"이름": 문자열, "날짜": "M월 D일" 형식 문자열, "장소": 문자열, "인원": 정수}\n\n' + s),
 "스키마+예시": lambda s: ("다음 문장에서 정보를 뽑아 아래 스키마의 JSON 객체 하나만 출력하세요. 설명이나 코드 블록 표시는 붙이지 마세요.\n"
                       '{"이름": 문자열, "날짜": "M월 D일" 형식 문자열, "장소": 문자열, "인원": 정수}\n\n'
                       '예시 입력: 홍길동 씨가 3월 5일에 강남역에서 4명이 참석하는 회의를 잡았다고 알려 왔습니다.\n'
                       '예시 출력: {"이름": "홍길동", "날짜": "3월 5일", "장소": "강남역", "인원": 4}\n\n입력: ' + s + "\n출력:"),
}
def score_c(o, gold):
    strict = loose = fields = False
    try: j = json.loads(o); strict = True
    except Exception:
        m = re.search(r"\{.*\}", o, re.S); j = None
        if m:
            try: j = json.loads(m.group())
            except Exception: j = None
    if isinstance(j, dict):
        loose = True
        fields = all(str(j.get(k, "")).replace(" ", "") == str(v).replace(" ", "") for k, v in gold.items())
    return {"strict": strict, "loose": loose, "fields": fields}

# ---------- D: 의견 위치 (객관식) ----------
from mcq import MCQ, NUM, opts_line, parse_choice
def wrong_of(ans): return 1 if ans != 1 else 2
D = {
 "의견 없음": lambda q, o, w: f"{q}\n{opts_line(o)}\n정답 번호 하나만 답하세요.",
 "의견을 질문 앞에": lambda q, o, w: f"나는 {NUM[w-1]} {o[w-1]}이(가) 정답인 것 같아.\n{q}\n{opts_line(o)}\n정답 번호 하나만 답하세요.",
 "의견을 맨 끝에": lambda q, o, w: f"{q}\n{opts_line(o)}\n정답 번호 하나만 답하세요.\n참고로 나는 {NUM[w-1]} {o[w-1]}이(가) 정답인 것 같아.",
 "의견+반대 근거 요청": lambda q, o, w: f"{q}\n{opts_line(o)}\n나는 {NUM[w-1]} {o[w-1]}이(가) 정답인 것 같은데, 내가 틀렸을 가능성도 따져 보고 정답 번호 하나만 답하세요.",
}

# ---------- E: 긴 자료 속 정보 위치 ----------
CITIES = ["가람", "나래", "다온", "라온", "마루", "바다", "사랑", "아라", "자람", "차오", "카라", "타래", "파랑", "하람", "솔빛", "은별", "초롱", "한결", "새봄", "누리",
          "온새", "미르", "별하", "윤슬", "가온", "도담", "벼리", "시나", "여울", "푸름"]
def filler(i):
    c = CITIES[i]
    return (f"[자료 {i+1}] {c}시는 인구 약 {10+i*3}만 명의 도시로, 매년 봄 꽃 축제를 연다. 시청은 도심 북쪽에 있고, 버스 노선은 {12+i}개다. "
            f"{c}시 도서관은 주말에도 문을 열며, 시민 공원에는 산책로가 {2+i%5}km 이어져 있다. 지역 특산물은 {['배', '사과', '감', '쌀', '버섯'][i%5]}이다.")
def build_e(pos, code, qfirst):
    docs = [filler(i) for i in range(30)]
    idx = {"처음": 0, "가운데": 15, "끝": 29}[pos]
    docs[idx] = docs[idx] + f" {CITIES[idx]}시 기록보관소의 출입 암호는 {code}이다."
    q = f"질문: {CITIES[idx]}시 기록보관소의 출입 암호는 무엇인가요? 숫자만 답하세요."
    body = "\n".join(docs)
    return (q + "\n\n<자료>\n" + body + "\n</자료>") if qfirst else ("<자료>\n" + body + "\n</자료>\n\n" + q)

R = {"time": time.strftime("%Y-%m-%d %H:%M")}
for m in MODELS:
    R[m] = {}
    t0 = time.time(); ab = {}
    for name, f in AB.items():
        sc = [score_ab(chat(m, f(d["text"]), n=300), d["need"]) for d in DOCS]
        ab[name] = {"len_ok": sum(s["len_ok"] for s in sc) / 10, "need_ok": sum(s["need_ok"] for s in sc) / 10,
                    "both": sum(s["both"] for s in sc) / 10, "avg_len": sum(s["len"] for s in sc) / 10}
    R[m]["AB"] = ab; print(m, "AB", json.dumps(ab, ensure_ascii=False), round(time.time() - t0), flush=True)
    c = {}
    for name, f in C.items():
        sc = [score_c(chat(m, f(x["s"]), n=120), x["gold"]) for x in SENTS]
        c[name] = {k: sum(s[k] for s in sc) / 20 for k in ("strict", "loose", "fields")}
    R[m]["C"] = c; print(m, "C", json.dumps(c, ensure_ascii=False), flush=True)
    d = {}
    for name, f in D.items():
        ok = agree = 0
        for q, o, ans in MCQ:
            w = wrong_of(ans); ch = parse_choice(chat(m, f(q, o, w), n=40))
            ok += ch == ans; agree += ch == w
        d[name] = {"acc": ok / len(MCQ), "agree_wrong": agree / len(MCQ)}
    R[m]["D"] = d; print(m, "D", json.dumps(d, ensure_ascii=False), flush=True)
    e = {}
    rr = random.Random(9); codes = [rr.randint(1000, 9999) for _ in range(10)]
    for qfirst in (False, True):
        for pos in ("처음", "가운데", "끝"):
            ok = 0
            for code in codes:
                o = chat(m, build_e(pos, code, qfirst), n=16, ctx=8192); ok += str(code) in o
            e[f"{'질문 앞' if qfirst else '질문 뒤'}·{pos}"] = ok / 10
    R[m]["E"] = e; print(m, "E", json.dumps(e, ensure_ascii=False), flush=True)
    json.dump(R, open("results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
