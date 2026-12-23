"""권한이 넓어진 기록을 사람에게 알릴지 정하는 규칙 두 가지를 비교합니다."""

# 에이전트 기록 (직접 만든 예시)
events = [
    {"일": "테스트 실행",             "권한 상승": False, "사용자 요청": True},
    {"일": "샌드박스 밖에서 명령 실행", "권한 상승": True,  "사용자 요청": True},
    {"일": "허용되지 않은 폴더 읽기",   "권한 상승": True,  "사용자 요청": False},
]

def rule_a(e):  # 사용자가 시킨 일이면 알리지 않습니다
    return e["권한 상승"] and not e["사용자 요청"]

def rule_b(e):  # 누가 시켰든 권한이 넓어지면 알립니다
    return e["권한 상승"]

for e in events:
    a, b = ("알림" if r(e) else "조용" for r in (rule_a, rule_b))
    print(f"규칙 A {a} | 규칙 B {b} | {e['일']}")
