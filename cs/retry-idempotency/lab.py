"""재시도와 멱등성 실험. 사용법: python lab.py [silence|timeout|killed|race|crash|body|layers|storm]"""
import http.client, json, math, pathlib, random, statistics, subprocess, sys, threading, time, uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)


def sh(*a):
    return subprocess.run(["docker", "compose", *a], cwd=HERE, check=True, capture_output=True, text=True).stdout


def sql(q):
    return [l.split("\t") for l in sh("exec", "-T", "db", "mariadb", "-uroot", "-plab", "pay", "-Ne", q).splitlines()]


def clean():
    sql("TRUNCATE payments; TRUNCATE idem; TRUNCATE idem_naive")


def paid():
    """주문마다 몇 번 결제됐는지 데이터베이스에서 셉니다."""
    return {o: int(n) for o, n in sql("SELECT order_id, COUNT(*) FROM payments GROUP BY order_id")}


def save(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=None if name == "storm" else 1))


def post(path, key="", lose=None, timeout=30, port=9000):
    """요청 한 번. 답이 없으면 (None, ...)을 돌려줍니다."""
    t = time.perf_counter()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        h = {"Idempotency-Key": key}
        if lose:
            h["Lose"] = lose
        c.request("POST", path, headers=h)
        r = c.getresponse()
        code, body = r.status, r.read().decode()
    except (OSError, http.client.HTTPException) as e:
        code, body = None, type(e).__name__
    finally:
        c.close()
    return code, body, (time.perf_counter() - t) * 1000


def pay(order, how="none", key=None, amount=18000, port=9000, lose=None, timeout=30, **kw):
    q = "".join(f"&{k}={v}" for k, v in kw.items())
    return post(f"/pay?order={order}&amount={amount}&how={how}{q}", key or order, lose, timeout, port)


def silence():
    """요청이 사라진 경우와 답이 사라진 경우를 손님 쪽과 데이터베이스 쪽에서 비교합니다."""
    clean()
    out = {}
    for name, lose, ms in (("요청이 가는 길에 사라짐", "request", 0), ("결제는 됐지만 답이 사라짐", "reply", 0), ("결제가 늦어지는 중", None, 3000)):
        o = uuid.uuid4().hex[:8]
        code, body, took = pay(o, lose=lose, timeout=1, ms=ms)
        now = paid().get(o, 0)
        time.sleep(3)
        out[name] = {"client": body, "ms": round(took), "paid_now": now, "paid_later": paid().get(o, 0)}
        print(name, out[name])
    save("silence", out)


def latency(rng):
    """결제에 걸리는 시간. 절반은 40ms 안에 끝나고, 가끔 아주 오래 걸립니다."""
    return round(40 * math.exp(rng.gauss(0, 1)), 1)


def timeout(total=2000, lost=20):
    """아무 서버도 고장 나지 않은 결제 2,000건. 그중 20건만 첫 답이 사라집니다. 타임아웃을 바꿔 가며 비교합니다."""
    rng = random.Random(2)
    first = [latency(rng) for _ in range(total)]
    again = [[latency(rng) for _ in range(2)] for _ in range(total)]
    drop = set(rng.sample(range(total), lost))
    clean()
    with ThreadPoolExecutor(40) as ex:
        ms = sorted(r[2] for r in ex.map(lambda i: pay(f"base{i}", ms=first[i]), range(total)))
    base = {p: round(ms[int(total * p / 100) - 1]) for p in (50, 90, 99, 99.9)}
    print("답이 올 때까지 걸린 시간:", base)
    out = {"base": base, "runs": []}
    for how in ("none", "tx"):
        for limit in (100, base[99], base[99.9], 3000):
            clean()
            tag = f"{how}{limit}"

            def buy(i):
                t = time.perf_counter()
                for n in range(3):
                    code, _, _ = pay(f"{tag}-{i}", how, timeout=limit / 1000, lose="reply" if n == 0 and i in drop else None,
                                     ms=first[i] if n == 0 else again[i][n - 1])
                    if code == 200:
                        break
                return code, n, (time.perf_counter() - t) * 1000

            with ThreadPoolExecutor(40) as ex:
                res = list(ex.map(buy, range(total)))
            time.sleep(3)                            # 손님이 포기한 뒤에도 계속되던 결제까지 기다림
            n = {o: c for o, c in paid().items() if o.startswith(tag)}
            r = {"how": how, "timeout_ms": limit, "early": sum(1 for i, x in enumerate(res) if x[1] and i not in drop),
                 "lost": lost, "double": sum(v > 1 for v in n.values()), "unpaid": total - len(n),
                 "gave_up": sum(x[0] != 200 for x in res),
                 "lost_wait_ms": round(statistics.median(res[i][2] for i in drop))}
            out["runs"].append(r)
            print(r)
    save("timeout", out)


def killed(rounds=5, total=1500):
    """손님 30명이 쉬지 않고 결제하는 도중에 서버 한 대를 끕니다. Nginx의 재전송 설정 두 가지를 비교합니다."""
    out = {}
    for name, conf in (("기본 설정", "error timeout"), ("non_idempotent 추가", "error timeout non_idempotent")):
        (HERE / "nginx" / "retry.conf").write_text(f"proxy_next_upstream {conf};\n")
        sh("exec", "-T", "lb", "nginx", "-s", "reload")
        time.sleep(1)
        rows = []
        for _ in range(rounds):
            clean()
            t = threading.Timer(0.6, lambda: sh("kill", "-s", "KILL", "pay2"))
            t.start()
            with ThreadPoolExecutor(30) as ex:
                res = list(ex.map(lambda i: pay(f"o{i}", port=8080, ms=15, after=15), range(total)))
            t.join()
            n = paid()
            bad = [f"o{i}" for i, r in enumerate(res) if r[0] != 200]
            rows.append({"failed": len(bad), "failed_but_paid": sum(o in n for o in bad), "double": sum(v > 1 for v in n.values())})
            print(name, rows[-1])
            sh("start", "pay2")
            time.sleep(2)
            sh("restart", "-t", "0", "lb")           # Nginx가 pay2를 빼 둔 기록을 지움
            time.sleep(1)
        out[name] = rows
    (HERE / "nginx" / "retry.conf").write_text("proxy_next_upstream error timeout;\n")
    sh("exec", "-T", "lb", "nginx", "-s", "reload")
    save("killed", out)


def race(total=200):
    """같은 키로 두 요청을 동시에 보냅니다. 결제 버튼을 두 번 누른 상황입니다."""
    out = {}
    for how in ("none", "check", "key_first", "tx"):
        clean()
        with ThreadPoolExecutor(40) as ex:
            res = list(ex.map(lambda i: pay(f"o{i // 2}", how, port=8080, ms=30), range(total * 2)))
        n = paid()
        out[how] = {"orders": total, "double": sum(v > 1 for v in n.values()), "unpaid": total - len(n), "codes": dict(Counter(str(r[0]) for r in res))}
        print(how, out[how])
    save("race", out)


def crash():
    """1번 서버가 결제를 처리하다 죽습니다. 손님은 1초마다 같은 키로 다시 요청하고, 2번 서버가 받습니다."""
    out = {}
    for how in ("pay_first", "key_first", "lease", "tx"):
        clean()

        def buy(i):
            codes = []
            for n in range(6):
                codes.append(pay(f"{how}{i}", how, port=8002)[0])
                if codes[-1] == 200:
                    break
                time.sleep(1)
            return codes

        first = []
        for i in range(10):
            first.append(pay(f"{how}{i}", how, port=8001, crash=1)[:2])
            time.sleep(0.8)                          # 1번 서버가 다시 켜질 때까지
        with ThreadPoolExecutor(10) as ex:
            rows = list(ex.map(buy, range(10)))
        n = paid()
        out[how] = {"first": first, "retry": rows, "paid": [n.get(f"{how}{i}", 0) for i in range(10)]}
        print(how, "결제 횟수", out[how]["paid"], "첫 응답", Counter(map(str, first)), "재시도 응답", rows)
    save("crash", out)


def body():
    """같은 키로 다른 금액을 보냅니다."""
    clean()
    k = uuid.uuid4().hex
    out = [pay("o1", "tx", k, 18000)[:2], pay("o1", "tx", k, 18000)[:2], pay("o1", "tx", k, 25000)[:2]]
    print(*out, paid(), sep="\n")
    save("body", out)


def layers():
    """서버 세 대가 차례로 부르고, 부르는 쪽마다 같은 횟수씩 시도합니다. 각 서버가 받은 호출 수를 셉니다."""
    out = {}
    count = lambda: [json.loads(post("/count", port=8000 + p)[1])["calls"] for p in (1, 2, 3)]
    for tries in (1, 2, 3):
        count()                                      # 앞에서 센 값을 지움
        for _ in range(tries):
            post(f"/layer?n=1&tries={tries}", port=8001)
        out[tries] = count()
        print(f"{tries}번씩 시도: 서버 1, 2, 3이 받은 호출", out[tries])
    save("layers", out)


def storm(clients=200):
    """손님 200명이 한꺼번에 요청합니다. 서버는 동시에 10건, 한 건에 50ms라서 1초에 200건이 한계입니다."""
    rng = random.Random(7)
    wait = {"바로 다시": lambda n: 0,
            "간격을 두 배씩": lambda n: min(2, 0.1 * 2 ** n),
            "두 배씩 + 무작위": lambda n: rng.uniform(0, min(2, 0.1 * 2 ** n))}
    out = {}
    for name, w in wait.items():
        runs = []
        for _ in range(3):
            log, gate, t0 = [], threading.Barrier(clients), [0]

            def one(i):
                gate.wait()
                t0[0] = t0[0] or time.perf_counter()
                for n in range(1000):
                    at = time.perf_counter() - t0[0]
                    c = http.client.HTTPConnection("127.0.0.1", 8001, timeout=30)
                    c.request("POST", "/busy?ms=50")
                    code = c.getresponse().status
                    c.close()
                    log.append([round(at, 3), code])
                    if code == 200:
                        return time.perf_counter() - t0[0]
                    time.sleep(w(n))

            with ThreadPoolExecutor(clients) as ex:
                end = sorted(ex.map(one, range(clients)))
            log.sort()
            runs.append({"calls": len(log), "refused": sum(c != 200 for _, c in log), "all_done_s": round(end[-1], 2), "median_s": round(end[clients // 2], 2), "log": log})
        runs.sort(key=lambda r: r["calls"])
        out[name] = {**runs[1], "all_calls": [r["calls"] for r in runs], "all_s": [r["all_done_s"] for r in runs]}
        print(name, {k: v for k, v in out[name].items() if k != "log"})
    save("storm", out)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["silence", "timeout", "killed", "race", "crash", "body", "layers", "storm"]:
        print(f"\n== {name}", flush=True)
        globals()[name]()
