"""가상의 문구점 '동이상사'의 도구들. 모델은 이 파일을 볼 수 없고, 아래 SPEC(이름·설명·입력 형식)만 글자로 받습니다."""
import ast, operator, re

STOCK = {"연필": 340, "공책": 125, "지우개": 0, "가위": 48, "풀": 77, "색종이": 210}
ORDERS = {"A-1024": "배송 중 (12월 23일 도착 예정)", "A-1077": "상품 준비 중", "B-2001": "배송 완료 (12월 20일)"}
SCHEDULE = {"2026-12-23": "14시 거래처 회의", "2026-12-24": "10시 재고 실사", "2026-12-25": "휴무", "2026-12-28": "16시 신제품 촬영",
            "2026-12-29": "11시 세무 상담", "2026-12-30": "15시 송년 회식", "2026-12-31": "13시 연말 정산 마감", "2027-01-04": "9시 새해 첫 회의",
            "2027-01-05": "17시 창고 점검", "2027-01-08": "12시 면접"}
WEATHER = {"서울": "맑음, 영하 3도", "부산": "흐림, 6도", "제주": "비, 11도", "대전": "눈, 영하 1도"}
SENT = []

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}
def _ev(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](_ev(n.left), _ev(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](_ev(n.operand))
    raise ValueError("사칙연산만 계산할 수 있습니다")

def calculate(expression):
    e = str(expression).replace("×", "*").replace("÷", "/").replace(",", "")
    return str(_ev(ast.parse(e, mode="eval").body))
def get_stock(item): return f"{item} 재고 {STOCK[item]}개" if item in STOCK else f"오류: '{item}'은(는) 등록되지 않은 상품입니다"
def get_order_status(order_id): return ORDERS.get(order_id, f"오류: 주문 {order_id}을(를) 찾을 수 없습니다")
def get_weather(city): return WEATHER.get(city, f"오류: {city}의 날씨 정보가 없습니다")
def get_schedule(date):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date)):
        return "오류: 날짜 형식이 잘못되었습니다. YYYY-MM-DD 형식으로 다시 보내 주세요. 예: 2026-03-02"
    return f"{date} 일정: {SCHEDULE.get(date, '일정 없음')}"
def send_message(to, text):
    SENT.append((to, text)); return f"{to}에게 메시지를 보냈습니다"

FUNCS = {f.__name__: f for f in (calculate, get_stock, get_order_status, get_weather, get_schedule, send_message)}

def spec(name, desc, /, **params):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()}, "required": list(params)}}}

SPEC = [
    spec("calculate", "사칙연산 식을 정확하게 계산합니다.", expression="계산할 식. 예: 12*(3+4)"),
    spec("get_stock", "문구점 상품의 현재 재고 수량을 조회합니다.", item="상품 이름. 예: 연필"),
    spec("get_order_status", "주문 번호로 배송 상태를 조회합니다.", order_id="주문 번호. 예: A-1000"),
    spec("get_weather", "도시의 오늘 날씨를 조회합니다.", city="도시 이름. 예: 서울"),
    spec("get_schedule", "특정 날짜의 회사 일정을 조회합니다.", date="날짜. YYYY-MM-DD 형식. 예: 2026-03-02"),
    spec("send_message", "사내 직원에게 메시지를 보냅니다.", to="받는 사람 이름", text="보낼 내용"),
]

# 질문 26개: (질문, 불러야 하는 도구 또는 None, 인자에 들어 있어야 하는 글자)
QUESTIONS = [
    ("347 곱하기 862는 얼마야?", "calculate", ["347", "862"]), ("1250원짜리 공책 38권이면 총 얼마야?", "calculate", ["1250", "38"]), ("98765에서 45678을 빼 줘.", "calculate", ["98765", "45678"]),
    ("연필 몇 자루 남았어?", "get_stock", ["연필"]), ("지금 가위 재고 확인해 줘.", "get_stock", ["가위"]), ("손님이 색종이를 찾는데 매장에 있어?", "get_stock", ["색종이"]),
    ("주문 A-1024 어디쯤 왔어?", "get_order_status", ["A-1024"]), ("B-2001 배송 끝났는지 봐 줘.", "get_order_status", ["B-2001"]), ("A-1077 주문한 손님이 언제 오냐고 물어보네. 상태 좀 알려 줘.", "get_order_status", ["A-1077"]),
    ("오늘 부산 날씨 어때?", "get_weather", ["부산"]), ("제주로 출장 가는데 우산 챙겨야 할까?", "get_weather", ["제주"]), ("지금 대전에 눈 와?", "get_weather", ["대전"]),
    ("2026년 12월 24일에 회사 일정 있어?", "get_schedule", ["2026-12-24"]), ("내일 일정 알려 줘.", "get_schedule", ["2026-12-23"]), ("12월 31일에 무슨 일 있지?", "get_schedule", ["2026-12-31"]),
    ("민수에게 회의가 3시로 바뀌었다고 전해 줘.", "send_message", ["민수", "3시"]), ("지영 씨한테 샘플 도착했다고 메시지 보내 줘.", "send_message", ["지영", "샘플"]), ("현우에게 오늘 고생했다고 한마디 보내 줘.", "send_message", ["현우", "고생"]),
    ("안녕! 반가워.", None, []), ("'감사합니다'를 영어로 뭐라고 해?", None, []), ("물이 얼음이 되는 현상을 뭐라고 불러?", None, []), ("짧은 동시 한 편 지어 줘.", None, []),
    ("고양이와 강아지의 차이를 한 문장으로 말해 줘.", None, []), ("'기쁘다'의 반대말은 뭐야?", None, []), ("한글을 만든 왕은 누구야?", None, []), ("너는 무엇을 도와줄 수 있어?", None, []),
]

# 도구 개수 실험용으로 더하는 도구 44개. 질문의 정답이 바뀌지 않도록 하는 일이 다른 것만 넣었습니다.
EXTRA = [spec(n, d, **{p: q}) for n, d, p, q in [
    ("get_price", "상품의 판매 가격을 조회합니다.", "item", "상품 이름"), ("get_supplier", "상품을 납품하는 거래처를 조회합니다.", "item", "상품 이름"),
    ("update_price", "상품의 판매 가격을 변경합니다.", "item", "상품 이름"), ("cancel_order", "주문을 취소합니다.", "order_id", "주문 번호"),
    ("create_order", "새 주문을 등록합니다.", "item", "상품 이름"), ("refund_order", "주문을 환불 처리합니다.", "order_id", "주문 번호"),
    ("get_invoice", "주문의 세금계산서를 조회합니다.", "order_id", "주문 번호"), ("get_review", "상품의 고객 후기를 조회합니다.", "item", "상품 이름"),
    ("add_schedule", "회사 일정을 새로 등록합니다.", "date", "날짜"), ("delete_schedule", "회사 일정을 삭제합니다.", "date", "날짜"),
    ("get_holiday", "공휴일 목록을 조회합니다.", "year", "연도"), ("get_air_quality", "도시의 미세먼지 농도를 조회합니다.", "city", "도시 이름"),
    ("get_exchange_rate", "외화 환율을 조회합니다.", "currency", "통화 코드"), ("get_employee", "직원의 부서와 직책을 조회합니다.", "name", "직원 이름"),
    ("get_attendance", "직원의 출근 기록을 조회합니다.", "name", "직원 이름"), ("request_vacation", "휴가를 신청합니다.", "date", "날짜"),
    ("approve_expense", "비용 청구를 승인합니다.", "expense_id", "청구 번호"), ("get_sales_report", "월별 매출 보고서를 조회합니다.", "month", "월"),
    ("get_visitor_count", "매장 방문자 수를 조회합니다.", "date", "날짜"), ("search_customer", "고객 정보를 검색합니다.", "name", "고객 이름"),
    ("add_customer", "고객을 새로 등록합니다.", "name", "고객 이름"), ("get_points", "고객의 적립 포인트를 조회합니다.", "name", "고객 이름"),
    ("print_label", "상품 라벨을 인쇄합니다.", "item", "상품 이름"), ("open_door", "매장 출입문을 엽니다.", "door", "문 이름"),
    ("set_temperature", "매장 냉난방 온도를 설정합니다.", "degree", "온도"), ("play_music", "매장 음악을 재생합니다.", "genre", "음악 종류"),
    ("turn_on_light", "매장 조명을 켭니다.", "zone", "구역"), ("get_camera_image", "매장 카메라 사진을 가져옵니다.", "camera", "카메라 이름"),
    ("read_file", "파일 내용을 읽습니다.", "path", "파일 경로"), ("write_file", "파일에 내용을 저장합니다.", "path", "파일 경로"),
    ("search_web", "인터넷에서 웹 문서를 검색합니다.", "query", "검색어"), ("get_news", "주제별 최신 뉴스를 조회합니다.", "topic", "주제"),
    ("get_stock_price", "증권 시장의 주식 가격을 조회합니다.", "ticker", "종목 코드"), ("book_room", "회의실을 예약합니다.", "room", "회의실 이름"),
    ("book_train", "기차표를 예매합니다.", "destination", "도착역"), ("call_taxi", "택시를 부릅니다.", "address", "주소"),
    ("track_flight", "항공편 운항 정보를 조회합니다.", "flight", "편명"), ("create_coupon", "할인 쿠폰을 만듭니다.", "rate", "할인율"),
    ("post_notice", "매장 공지를 게시합니다.", "text", "공지 내용"), ("get_parking", "주차장 빈자리를 조회합니다.", "lot", "주차장 이름"),
    ("get_warranty", "상품 보증 기간을 조회합니다.", "item", "상품 이름"), ("report_issue", "시설 고장을 신고합니다.", "place", "장소"),
    ("get_wifi_password", "매장 와이파이 비밀번호를 조회합니다.", "zone", "구역"), ("start_backup", "데이터 백업을 시작합니다.", "target", "대상"),
]]
