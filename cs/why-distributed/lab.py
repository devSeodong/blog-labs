"""서버 한 대와 여러 대를 비교하는 실험. 사용법: python lab.py [scale|shared|down|busy|cart|stock]"""
import http.client, json, pathlib, subprocess, sys, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)


def sh(*a):
    return subprocess.run(["docker", "compose", *a], cwd=HERE, check=True, capture_output=True, text=True).stdout


def use(n):
    """로드밸런서가 서버 1번부터 n번까지만 쓰게 합니다."""
    rows = "".join(f"  server 172.30.0.1{i}:8000;\n" for i in range(1, n + 1))
    (HERE / "nginx" / "upstream.conf").write_text("upstream shop {\n  zone shop 64k;\n" + rows + "}\n")
    sh("exec", "-T", "lb", "nginx", "-s", "reload")
    time.sleep(1)


def call(method, path):
    t = time.perf_counter()
    try:
        c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=15)
        c.request(method, path)
        r = c.getresponse()
        body, code = r.read(), r.status
        c.close()
    except (OSError, http.client.HTTPException) as e:
        body, code = b"", type(e).__name__
    return code, (json.loads(body) if code == 200 else None), (time.perf_counter() - t) * 1000


def sql(q):
    return sh("exec", "-T", "db", "mariadb", "-uroot", "-plab", "shop", "-Ne", q).strip()


def save(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))


def load(path, total, users):
    """손님 users명이 주문을 total건 넣습니다. 앞 주문이 끝나면 바로 다음 주문을 넣습니다."""
    t = time.perf_counter()
    with ThreadPoolExecutor(users) as ex:
        res = list(ex.map(lambda _: call("POST", path), range(total)))
    sec = time.perf_counter() - t
    ms = sorted(r[2] for r in res)
    return {"seconds": round(sec, 2), "per_sec": round(total / sec, 1), "median_ms": round(ms[total // 2]),
            "p95_ms": round(ms[int(total * .95)]), "ok": sum(r[0] == 200 for r in res),
            "by_server": dict(sorted(Counter(r[1]["server"] for r in res if r[1]).items()))}


def scale(path="/order", name="scale", total=600):
    """컴퓨터 상태가 그때그때 달라서 1, 2, 3, 6대를 세 바퀴 돌며 재고 중간값을 고릅니다."""
    runs = {n: [] for n in (1, 2, 3, 6)}
    for _ in range(3):
        for n in runs:
            use(n)
            load(path, 40, 30)                 # 몸풀기
            runs[n].append(load(path, total, 30))
    print(f"서버 수 | {total}건이 끝난 시간 | 초당 주문 | 응답 중간값 | 느린 5% 기준")
    out = {}
    for n, rs in runs.items():
        r = sorted(rs, key=lambda r: r["per_sec"])[1]
        out[n] = {**r, "runs_per_sec": [x["per_sec"] for x in rs]}
        print(f"{n}대 | {r['seconds']}초 | {r['per_sec']}건 | {r['median_ms']}ms | {r['p95_ms']}ms | {r['ok']}건 성공, 세 번의 값 {out[n]['runs_per_sec']}")
    save(name, out)


def shared():
    scale("/order-db", "shared", 200)


def down():
    """초당 30건을 21초 동안 보내면서 4초에 끄고 17초에 다시 켭니다."""
    out = {}
    for name, n, path, victim in (("서버 1대", 1, "/order", "shop1"), ("서버 3대", 3, "/order", "shop2"),
                                  ("서버 3대, DB를 끔", 3, "/order-db", "db")):
        use(n)
        load(path, 30, 10)
        rows, t0 = [], time.perf_counter()

        def one(i):
            time.sleep(max(0, i / 30 - (time.perf_counter() - t0)))
            at = time.perf_counter() - t0
            code, body, ms = call("POST", path)
            rows.append([round(at, 2), code, round(ms), body and body["server"]])

        def breaker():
            time.sleep(4)
            sh("kill", "-s", "KILL", victim)
            time.sleep(max(0, 17 - (time.perf_counter() - t0)))
            sh("start", victim)

        b = threading.Thread(target=breaker)
        b.start()
        with ThreadPoolExecutor(400) as ex:
            list(ex.map(one, range(21 * 30)))
        b.join()
        rows.sort()
        fail = [r for r in rows if r[1] != 200]
        slow = [r for r in rows if r[1] == 200 and r[2] > 900]
        out[name] = {"sent": len(rows), "failed": len(fail), "slow_ok": len(slow),
                     "codes": dict(Counter(str(r[1]) for r in fail)),
                     "fail_from_to": [fail[0][0], fail[-1][0]] if fail else None, "rows": rows}
        print(f"{name}: {len(rows)}건 중 실패 {len(fail)}건 {out[name]['codes']}, 실패 구간 {out[name]['fail_from_to']}초, 1초쯤 늦은 성공 {len(slow)}건")
        time.sleep(3)
        for _ in range(30):
            if all(call("POST", path)[0] == 200 for _ in range(3)):
                break
            time.sleep(1)
    save("down", out)


def busy():
    """서버 3대가 쉴 틈 없이 바쁠 때 한 대를 끕니다. 네 번 반복합니다."""
    out = []
    for _ in range(4):
        use(3)
        load("/order", 60, 30)
        t = threading.Timer(1.5, lambda: sh("kill", "-s", "KILL", "shop2"))
        t.start()
        with ThreadPoolExecutor(30) as ex:
            res = list(ex.map(lambda _: call("POST", "/order"), range(600)))
        t.join()
        sh("start", "shop2")
        time.sleep(2)
        out.append(dict(Counter(str(r[0]) for r in res)))
        print("600건의 응답 코드:", out[-1])
    save("busy", out)


def cart():
    """한 손님이 상품 9개를 담고 장바구니를 여섯 번 엽니다."""
    out = {}
    for n, store in ((1, "memory"), (3, "memory"), (3, "redis")):
        use(n)
        user = f"{n}-{store}-{time.time_ns()}"
        for i in range(9):
            call("POST", f"/cart/add?user={user}&item={i + 1}&store={store}")
        seen = []
        for _ in range(6):
            _, b, _ = call("GET", f"/cart?user={user}&store={store}")
            seen.append([b["server"], [int(x) for x in b["result"]]])
        out[f"{n}대, {store}"] = seen
        print(f"{n}대, {store}:", " / ".join(f"{s} {len(v)}개" for s, v in seen))
    save("cart", out)


def stock():
    """재고 10개짜리 상품을 60명이 동시에 삽니다."""
    out = {}
    for n, how in ((1, "lock"), (2, "lock"), (3, "lock"), (3, "db")):
        use(n)
        runs = []
        for _ in range(5):
            sql("UPDATE stock SET qty = 10 WHERE id = 2")
            with ThreadPoolExecutor(60) as ex:
                res = list(ex.map(lambda _: call("POST", f"/buy?how={how}"), range(60)))
            assert all(r[0] == 200 for r in res)
            runs.append([sum(r[1]["result"] for r in res), int(sql("SELECT qty FROM stock WHERE id = 2"))])
        out[f"{n}대, {how}"] = runs
        print(f"{n}대, {how}: [팔린 개수, 남은 재고] × 5번 =", runs)
    save("stock", out)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["scale", "shared", "down", "busy", "cart", "stock"]:
        print(f"\n== {name}")
        globals()[name]()
