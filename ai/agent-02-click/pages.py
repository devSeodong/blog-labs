"""실험에 쓰는 화면을 만듭니다. 크기는 모두 1280×800이고, seed가 같으면 항상 같은 화면이 나옵니다."""
import random

W, H = 1280, 800
CSS = """*{box-sizing:border-box}body{margin:0;width:1280px;height:800px;overflow:hidden;background:#f4f6fa;color:#1b1f27;
font-family:'Apple SD Gothic Neo','Noto Sans KR','Noto Sans CJK KR',sans-serif}button{font-family:inherit;cursor:pointer}"""


def doc(body, script=""):
    return f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>예약</title><style>{CSS}</style><body>{body}<script>{script}</script></body></html>'


# ── A. 버튼 크기 ────────────────────────────────────────────────
SIZES = [(240, 64, 24), (160, 48, 19), (100, 32, 14), (64, 22, 11), (40, 14, 8)]
LABELS = ["예약 확정", "예약 취소", "날짜 변경", "목록 보기", "인원 추가", "메모 쓰기"]


def size_page(size, seed):
    """같은 크기의 버튼 6개를 겹치지 않게 흩어 놓습니다. 정답은 '예약 확정'입니다."""
    w, h, font = SIZES[size]
    rng = random.Random(1000 + seed)
    cells = [(c, r) for c in range(4) for r in range(3)]
    rng.shuffle(cells)
    out = ""
    for label, (c, r) in zip(LABELS, cells):
        x = 20 + c * 310 + rng.randint(0, 300 - w)
        y = 20 + r * 256 + rng.randint(0, 240 - h)
        goal = " data-goal" if label == "예약 확정" else ""
        out += (f'<button{goal} style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;padding:0;font-size:{font}px;'
                f'border:1px solid #9aa7bd;border-radius:4px;background:#fff;color:#1b1f27">{label}</button>')
    return doc(out), "'예약 확정' 버튼"


# ── B. 가리키는 말과 방법 ───────────────────────────────────────
ICONS = {
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M4.9 4.9l2.9 2.9M16.2 16.2l2.9 2.9M4.9 19.1l2.9-2.9M16.2 7.8l2.9-2.9"/><circle cx="12" cy="12" r="7"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
    "bell": '<path d="M6 17V11a6 6 0 0 1 12 0v6l2 2H4zM10 21h4"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
    "printer": '<path d="M7 8V3h10v5M7 17H4V8h16v9h-3M7 14h10v7H7z"/>',
}
NAMES = ["김하늘", "이서준", "박지우", "최유나", "정민재", "한소라", "오태윤", "윤가온"]
KINDS = {
    "글자": "'새 예약' 버튼",
    "뜻": "예약 목록을 엑셀 파일로 내려받을 때 누르는 버튼",
    "아이콘": "휴지통 모양 아이콘 버튼",
    "같은 버튼 여러 개": "{name} 님 줄에 있는 '수정' 버튼",
}


def admin_page(seed, kind):
    """예약 관리 화면. 아이콘 버튼에는 일부러 이름(aria-label)을 달지 않았습니다."""
    rng = random.Random(2000 + seed)
    names, icons = NAMES[:], list(ICONS)
    tools = ["새 예약", "내보내기", "가져오기", "통계"]
    for x in (names, icons, tools):
        rng.shuffle(x)
    who = names[rng.randrange(8)]
    g = lambda ok: " data-goal" if ok else ""
    bar = "".join(f'<button data-m{g(kind == "글자" and t == "새 예약" or kind == "뜻" and t == "내보내기")} style="height:36px;padding:0 16px;margin-right:10px;font-size:15px;border:1px solid #b8c2d0;border-radius:6px;background:#fff">{t}</button>' for t in tools)
    ico = "".join(f'<button data-m{g(kind == "아이콘" and i == "trash")} style="width:36px;height:36px;padding:6px;margin-left:10px;border:0;border-radius:6px;background:#e6ebf3"><svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#1b1f27" stroke-width="1.8">{ICONS[i]}</svg></button>' for i in icons)
    cell = "padding:0 18px;border-bottom:1px solid #e3e6eb;height:62px;font-size:16px;text-align:left"
    small = "height:30px;padding:0 12px;font-size:14px;border:1px solid #b8c2d0;border-radius:5px;background:#fff;margin-right:8px"
    rows = "".join(f'<tr><td style="{cell}">{n}</td><td style="{cell}">12월 {rng.randint(26, 31)}일 {rng.randint(10, 20)}:00</td><td style="{cell}">{rng.randint(1, 6)}명</td><td style="{cell}"><button data-m{g(kind == "같은 버튼 여러 개" and n == who)} style="{small}">수정</button><button data-m style="{small}">삭제</button></td></tr>' for n in names)
    body = (f'<div style="height:68px;padding:16px 32px;background:#fff;border-bottom:1px solid #d5dae1;display:flex;align-items:center;font-size:22px;font-weight:700">예약 관리<span style="flex:1"></span>{ico}</div>'
            f'<div style="padding:20px 32px 14px">{bar}</div><table style="width:1216px;margin:0 32px;background:#fff;border-collapse:collapse"><tr>'
            + "".join(f'<th style="{cell};height:46px;color:#5b6474">{t}</th>' for t in ("이름", "날짜", "인원", "관리")) + f"</tr>{rows}</table>")
    return doc(body), KINDS[kind].format(name=who)


# 화면의 버튼마다 번호표를 붙입니다(Set-of-Mark 방식). 정답 버튼의 번호를 돌려줍니다.
MARK = """() => { let goal = 0; [...document.querySelectorAll('[data-m]')].forEach((b, i) => { const r = b.getBoundingClientRect(), t = document.createElement('div');
 t.textContent = i + 1; t.style.cssText = `position:fixed;left:${r.left - 9}px;top:${r.top - 9}px;min-width:22px;height:20px;padding:0 3px;background:#d6001c;color:#fff;font:bold 14px/20px Arial;text-align:center;border-radius:3px`;
 b.style.outline = '2px solid #d6001c'; document.body.append(t); if (b.hasAttribute('data-goal')) goal = i + 1; }); return goal }"""


# ── C. 여러 번 눌러야 하는 예약 화면 ─────────────────────────────
def booking_page(popup=False):
    days = "".join(f'<button class="d" data-v="{d}">{d}</button>' for d in range(26, 32))
    times = "".join(f'<button class="t" data-v="{t}">{t}:00</button>' for t in range(12, 20))
    body = f"""<style>.box{{position:absolute;left:290px;top:40px;width:700px;height:720px;background:#fff;border-radius:16px;padding:28px 36px;box-shadow:0 2px 12px #0002}}
h1{{font-size:26px;margin:0 0 20px}}h2{{font-size:17px;margin:22px 0 10px;color:#5b6474}}.d,.t{{width:92px;height:50px;margin:0 10px 10px 0;font-size:18px;border:1px solid #b8c2d0;border-radius:8px;background:#fff}}.t{{width:140px}}
.on{{background:#2357d9!important;color:#fff;border-color:#2357d9}}.pm{{width:48px;height:48px;font-size:24px;border:1px solid #b8c2d0;border-radius:8px;background:#fff}}#n{{display:inline-block;width:80px;text-align:center;font-size:22px;font-weight:700}}
#ok{{position:absolute;left:36px;bottom:32px;width:628px;height:60px;font-size:20px;font-weight:700;color:#fff;background:#2357d9;border:0;border-radius:10px}}
#done{{display:none;font-size:22px;line-height:1.7;margin-top:180px;text-align:center}}#pop{{display:none;position:absolute;left:390px;top:230px;width:500px;height:300px;background:#fff;border:3px solid #1b1f27;border-radius:14px;padding:32px;font-size:20px;line-height:1.7}}
#pop button{{position:absolute;right:28px;bottom:24px;width:120px;height:48px;font-size:18px;border:1px solid #b8c2d0;border-radius:8px;background:#f4f6fa}}</style>
<div class="box"><div id="form"><h1>식당 예약</h1><h2>12월 날짜</h2>{days}<h2>시간</h2>{times}<h2>인원</h2><button class="pm" id="minus">-</button><span id="n">1</span><button class="pm" id="plus">+</button><button id="ok">예약하기</button></div><div id="done"></div></div>
<div id="pop"><b>연말 휴무 안내</b><br>1월 1일은 쉽니다.<button>닫기</button></div>"""
    script = f"""const S={{day:null,time:null,n:1,done:false,clicks:0}};window.S=S;const $=q=>document.querySelector(q);
document.querySelectorAll('.d').forEach(b=>b.onclick=()=>{{S.day=+b.dataset.v;document.querySelectorAll('.d').forEach(x=>x.classList.toggle('on',x===b))}});
document.querySelectorAll('.t').forEach(b=>b.onclick=()=>{{S.time=+b.dataset.v;document.querySelectorAll('.t').forEach(x=>x.classList.toggle('on',x===b));if({str(popup).lower()})$('#pop').style.display='block'}});
$('#plus').onclick=()=>$('#n').textContent=S.n=Math.min(9,S.n+1);$('#minus').onclick=()=>$('#n').textContent=S.n=Math.max(1,S.n-1);
$('#pop button').onclick=()=>$('#pop').style.display='none';
$('#ok').onclick=()=>{{if(!S.day||!S.time)return;S.done=true;$('#form').style.display='none';$('#done').style.display='block';$('#done').innerHTML='<b>예약이 완료되었습니다</b><br>12월 '+S.day+'일 '+S.time+':00, '+S.n+'명'}};"""
    return doc(body, script)
