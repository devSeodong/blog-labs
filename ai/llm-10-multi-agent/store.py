"""가상의 문구점 '동이상사'. 심부름마다 새 가게를 만들고, 끝난 뒤 가게에 남은 기록(주문, 메시지)으로 채점합니다.
모델은 이 파일을 볼 수 없고, 아래 SPEC(이름·설명·입력 형식)만 글자로 받습니다."""
import random, re

ITEMS = ["연필", "공책", "지우개", "가위", "풀", "색종이", "형광펜", "스테이플러", "수첩", "테이프"]
SUPPLIERS = ["한빛문구", "새봄상사", "푸른종이", "다온물산", "가람유통"]
MANAGERS = ["민수", "지영", "현우", "수진", "태호"]

def eun(w):
    """받침이 있으면 은, 없으면 는을 붙입니다."""
    return w + ("은" if (ord(w[-1]) - 0xAC00) % 28 and "가" <= w[-1] <= "힣" else "는")

def spec(name, desc, /, **params):
    kind = lambda k: "integer" if k == "quantity" else "string"
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": kind(k), "description": v} for k, v in params.items()}, "required": list(params)}}}

SPEC = [
    spec("get_stock", "상품의 현재 재고 수량을 조회합니다.", item="상품 이름. 예: 연필"),
    spec("get_target", "상품의 목표 재고 수량을 조회합니다.", item="상품 이름. 예: 연필"),
    spec("get_supplier", "상품을 납품하는 거래처 이름을 조회합니다.", item="상품 이름. 예: 연필"),
    spec("get_phone", "거래처의 전화번호를 조회합니다.", supplier="거래처 이름"),
    spec("get_manager", "상품을 담당하는 직원 이름을 조회합니다.", item="상품 이름. 예: 연필"),
    spec("create_order", "거래처에 상품을 주문합니다.", supplier="거래처 이름", item="상품 이름", quantity="주문할 수량"),
    spec("send_message", "직원에게 메시지를 보냅니다.", to="받는 직원 이름", text="보낼 내용"),
]

class Store:
    def __init__(self, seed, closed=None):
        r = random.Random(seed)
        self.stock = {i: r.randint(5, 60) for i in ITEMS}
        self.target = {i: r.randint(70, 150) for i in ITEMS}
        self.supplier = {i: r.choice(SUPPLIERS) for i in ITEMS}
        self.phone = {s: f"02-{r.randint(200, 999)}-{r.randint(1000, 9999)}" for s in SUPPLIERS}
        self.manager = {i: r.choice(MANAGERS) for i in ITEMS}
        self.closed = closed or {}          # {쉬는 거래처: 대신 주문할 거래처}
        self.orders, self.sent = [], []

    def _item(self, table, item, label, unit=""):
        return f"{item}의 {label}: {table[item]}{unit}" if item in table else f"오류: '{item}'은(는) 등록되지 않은 상품입니다"
    def get_stock(self, item): return self._item(self.stock, item, "현재 재고", "개")
    def get_target(self, item): return self._item(self.target, item, "목표 재고", "개")
    def get_supplier(self, item): return self._item(self.supplier, item, "거래처")
    def get_manager(self, item): return self._item(self.manager, item, "담당 직원")
    def get_phone(self, supplier):
        return f"{supplier}의 전화번호: {self.phone[supplier]}" if supplier in self.phone else f"오류: '{supplier}'은(는) 등록되지 않은 거래처입니다"
    def create_order(self, supplier, item, quantity):
        if supplier not in SUPPLIERS: return f"오류: '{supplier}'은(는) 등록되지 않은 거래처입니다"
        if item not in ITEMS: return f"오류: '{item}'은(는) 등록되지 않은 상품입니다"
        if not re.fullmatch(r"[1-9]\d*", str(quantity)): return "오류: 수량은 1 이상의 정수여야 합니다"
        if supplier in self.closed:
            return f"오류: {eun(supplier)} 이번 주 휴무라 주문을 받지 않습니다. 이번 주에는 {self.closed[supplier]}에서 같은 상품을 주문할 수 있습니다"
        self.orders.append([supplier, item, int(quantity)])
        return f"주문 완료: {supplier}, {item} {quantity}개"
    def send_message(self, to, text):
        if to not in MANAGERS: return f"오류: '{to}'은(는) 등록되지 않은 직원입니다"
        self.sent.append([to, text]); return f"{to}에게 메시지를 보냈습니다"

    def run(self, name, args):
        if name not in {s["function"]["name"] for s in SPEC}: return f"오류: '{name}'이라는 도구는 없습니다"
        try: return getattr(self, name)(**args)
        except TypeError: return "오류: 입력 칸이 잘못되었습니다"

# 심부름 5종류. 숫자는 가장 적게 불러도 필요한 도구 호출 수입니다.
def tasks(kind, n=10, base=0):
    out = []
    for k in range(n):
        seed = base + kind * 100 + k; item = ITEMS[k % len(ITEMS)]; s = Store(seed)
        enough = kind in (3, 4, 6) and k % 5 == 4      # 5개 중 1개는 재고가 충분해서 아무것도 하면 안 되는 심부름
        t = {"kind": kind, "seed": seed, "item": item, "enough": enough}
        if kind == 1: t["q"] = f"{item} 재고가 몇 개인지 알려 줘."
        if kind == 2: t["q"] = f"{item} 납품하는 거래처의 전화번호를 알려 줘."
        if kind == 3: t["q"] = f"{item} 재고가 목표 재고보다 적으면, 모자란 수량만큼 {s.supplier[item]}에 주문해 줘. 충분하면 주문하지 마."
        if kind == 4: t["q"] = f"{item} 재고가 목표 재고보다 적으면, 모자란 수량만큼 그 상품을 납품하는 거래처에 주문해 줘. 충분하면 주문하지 마."
        if kind == 6: t["q"] = f"{item} 재고가 목표 재고보다 적으면, 모자란 수량만큼 그 상품을 납품하는 거래처에 주문하고, 담당 직원에게 몇 개 주문했는지 메시지로 알려 줘. 충분하면 아무것도 하지 마."
        out.append(t)
    return out

def open_store(t, surprise=False):
    s = Store(t["seed"])
    if t["enough"]: s.stock[t["item"]] = s.target[t["item"]] + 12
    if surprise:
        sup = s.supplier[t["item"]]; s.closed = {sup: next(x for x in SUPPLIERS if x != sup)}
    return s

def grade(t, s, final):
    """(정답 여부, 이유). 모델의 말이 아니라 가게에 남은 기록으로 채점합니다. 조회 심부름만 답의 글자를 봅니다."""
    i = t["item"]
    if t["kind"] == 1: return (str(s.stock[i]) in final, "답에 재고가 없음")
    if t["kind"] == 2: return (s.phone[s.supplier[i]] in final, "답에 전화번호가 없음")
    if t["enough"]: return (not s.orders and not s.sent, "재고가 충분한데 주문하거나 메시지를 보냄")
    sup = s.supplier[i]; sup = s.closed.get(sup, sup); qty = s.target[i] - s.stock[i]
    if not s.orders: return False, "주문하지 않음"
    if len(s.orders) > 1: return False, "여러 번 주문함"
    if s.orders[0] != [sup, i, qty]:
        return False, "수량이 틀림" if s.orders[0][:2] == [sup, i] else "거래처나 상품이 틀림"
    if t["kind"] == 6:
        if not s.sent: return False, "메시지를 보내지 않음"
        if len(s.sent) > 1: return False, "메시지를 여러 번 보냄"
        if s.sent[0][0] != s.manager[i] or str(qty) not in s.sent[0][1]: return False, "메시지 받는 사람이나 내용이 틀림"
    return True, ""
