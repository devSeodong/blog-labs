"""카프카, RabbitMQ, Redis를 같은 조건에서 비교하는 실험 다섯 가지.

docker compose up -d
pip install confluent-kafka pika redis
python lab.py            # 전부 (약 5분)
python lab.py order      # 하나만: order, scale, late, crash, broker

결과는 results/<실험>.json 에 저장됩니다.
"""
import json, os, pathlib, random, subprocess, sys, threading, time, uuid, warnings
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import pika, redis
from confluent_kafka import Consumer, Producer, TopicPartition
from confluent_kafka.admin import (AdminClient, AlterConfigOpType, ConfigEntry, ConfigResource,
                                   NewTopic, ResourceType)

warnings.filterwarnings("ignore", category=DeprecationWarning)   # pika 1.5의 BlockingConnection 안내
HERE = pathlib.Path(__file__).resolve().parent
KAFKA = "localhost:19092,localhost:29092,localhost:39092"
NAMES = {"kafka": "카프카 컨슈머 그룹", "kafka-6s": "카프카 (session.timeout.ms=6000)", "share": "카프카 셰어 그룹", "rabbit": "RabbitMQ 큐",
         "stream": "Redis Streams", "pubsub": "Redis Pub/Sub"}
admin = AdminClient({"bootstrap.servers": KAFKA})
rds = redis.Redis(decode_responses=True)


def new_topic(kind, partitions=3):
    """실험마다 새 이름을 써서 앞 실험의 메시지가 섞이지 않게 합니다."""
    name = f"{kind}-{uuid.uuid4().hex[:6]}"
    if kind in ("kafka", "share"):
        admin.create_topics([NewTopic(name, partitions, 3, config={"min.insync.replicas": "2"})])[name].result(15)
        time.sleep(1)
    if kind == "share":                                    # 셰어 그룹은 기본이 "지금부터"라서 "처음부터"로 바꿈
        admin.incremental_alter_configs([ConfigResource(ResourceType.GROUP, f"g-{name}", incremental_configs=[
            ConfigEntry("share.auto.offset.reset", "earliest", incremental_operation=AlterConfigOpType.SET)])])
    if kind == "rabbit":
        c = pika.BlockingConnection(); c.channel().exchange_declare(name, "fanout", durable=True); c.close()
    return name


def send(kind, topic, msgs, partition=None):
    """msgs = [{"id","key","ms"}]. partition(m)을 주면 카프카에서 파티션을 직접 고릅니다. 저장 위치를 돌려줍니다."""
    where = {}
    if kind in ("kafka", "share"):
        p = Producer({"bootstrap.servers": KAFKA, "acks": "all", "linger.ms": 0, "batch.num.messages": 1})
        for m in msgs:
            kw = {"partition": partition(m)} if partition else {"key": m["key"]}
            p.produce(topic, json.dumps(m), callback=lambda e, r, i=m["id"]: where.__setitem__(i, (r.partition(), r.offset())), **kw)
        assert p.flush(20) == 0
    elif kind == "rabbit":
        c = pika.BlockingConnection(); ch = c.channel(); ch.confirm_delivery()
        for m in msgs:
            ch.basic_publish(topic, "", json.dumps(m), pika.BasicProperties(delivery_mode=2))
        c.close()
    elif kind == "stream":
        for m in msgs: rds.xadd(topic, {"m": json.dumps(m)})
    else:
        for m in msgs: rds.publish(topic, json.dumps(m))
    return where


class Workers:
    """컨슈머 프로세스 여러 개를 띄우고 출력을 한곳에 모읍니다."""
    def __init__(self, kind, topic, group="g", env=None):
        self.env = {**os.environ, **(env or {})}
        self.kind, self.topic, self.group, self.ev, self.proc = kind, topic, f"{group}-{topic}", [], {}

    def add(self, name):
        p = subprocess.Popen([sys.executable, str(HERE / "worker.py"), self.kind, self.topic, self.group, name],
                             stdout=subprocess.PIPE, text=True, env=self.env)
        self.proc[name] = p
        threading.Thread(target=lambda: [self.ev.append(json.loads(l)) for l in p.stdout], daemon=True).start()

    def start(self, n):
        for i in range(n): self.add(f"C{i + 1}")
        self.until(lambda: sum(e["ev"] == "ready" for e in self.ev) >= n, 20)
        if self.kind == "kafka":                           # 파티션 배정이 끝날 때까지
            self.until(lambda: len(self.owners()) == 3 and self.settled(), 20)
        if self.kind == "share":
            time.sleep(6)                                  # 셰어 그룹은 배정 알림이 없어 넉넉히 기다림
        return self

    def owners(self):
        own = {}
        for e in list(self.ev):
            for p in e.get("add", []): own[p] = e["w"]
            for p in e.get("drop", []):
                if own.get(p) == e["w"]: own.pop(p)
        return own

    def settled(self):
        last = max((e["t"] for e in self.ev if e["ev"] in ("assign", "revoke")), default=0)
        return time.time() - last > 4

    def until(self, cond, timeout):
        end = time.time() + timeout
        while not cond():
            if time.time() > end: return False
            time.sleep(0.02)
        return True

    def done(self): return [e for e in list(self.ev) if e["ev"] == "done"]
    def started(self): return [e for e in list(self.ev) if e["ev"] == "start"]

    def kill(self, name):
        self.proc[name].kill(); self.proc[name].wait(); return time.time()

    def stop(self):
        for p in self.proc.values(): p.kill()


def table(head, rows):
    print("\n" + " | ".join(head)); print("-" * 60)
    for r in rows: print(" | ".join(str(x) for x in r))


def save(name, data):
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
    return data


# ── 1. 순서 ─────────────────────────────────────────────────────────────
def order():
    """주문 20건이 각각 접수→결제→배송 메시지 3개를 잇달아 보냅니다. 처리 시간은 10~150ms로 들쭉날쭉합니다.
    컨슈머 6개가 처리를 끝낸 순서가 접수→결제→배송과 달라진 주문을 셉니다. 카프카의 키는 주문 번호입니다."""
    rnd = random.Random(7)
    msgs = [{"id": i, "key": f"주문{i // 3 + 1}", "ms": rnd.randint(10, 150)} for i in range(60)]

    def run(kind):
        topic = new_topic(kind); w = Workers(kind, topic).start(6)
        where = send(kind, topic, msgs)
        w.until(lambda: len(w.done()) >= 60, 30); w.stop()
        by = defaultdict(list)
        for e in sorted(w.done(), key=lambda e: e["t"]): by[e["key"]].append(e["id"])
        broken = [k for k, v in by.items() if v != sorted(v)]
        parts = defaultdict(set)
        for m in msgs:
            if m["id"] in where: parts[m["key"]].add(where[m["id"]][0])
        return kind, {"done": len(w.done()), "per_worker": dict(sorted(Counter(e["w"] for e in w.done()).items())), "broken": len(broken), "broken_keys": broken, "by_key": by,
                      "partitions": {k: sorted(v) for k, v in parts.items()},
                      "partition_counts": dict(sorted(Counter(p for p, _ in where.values()).items()))}
    with ThreadPoolExecutor(4) as ex: res = dict(ex.map(run, ["kafka", "share", "rabbit", "stream"]))
    table(["시스템", "처리", "순서가 뒤집힌 주문(20건 중)", "파티션별 메시지 수"],
          [(NAMES[k], r["done"], r["broken"], r["partition_counts"]) for k, r in res.items()])
    return save("order", res)


# ── 2. 컨슈머 늘리기 ─────────────────────────────────────────────────────
def scale():
    """한 건에 50ms 걸리는 메시지 120개를 컨슈머 1, 2, 3, 6개로 처리합니다. 카프카 토픽은 파티션 3개입니다."""
    msgs = [{"id": i, "key": "k", "ms": 50} for i in range(120)]

    def run(kind):
        out = {}
        for n in (1, 2, 3, 6):
            topic = new_topic(kind); w = Workers(kind, topic).start(n)
            t0 = time.time(); send(kind, topic, msgs, partition=lambda m: m["id"] % 3)
            ok = w.until(lambda: len(w.done()) >= 120, 30); w.stop()
            d = w.done()
            out[n] = {"sec": round(max(e["t"] for e in d) - t0, 2), "done": len(d), "ok": ok,
                      "per_worker": dict(sorted(Counter(e["w"] for e in d).items()))}
        return kind, out
    with ThreadPoolExecutor(4) as ex: res = dict(ex.map(run, ["kafka", "share", "rabbit", "stream"]))
    table(["시스템", "1개", "2개", "3개", "6개", "6개일 때 일한 컨슈머 수"],
          [(NAMES[k], *(f"{r[n]['sec']}초" for n in r), len(r[6]["per_worker"])) for k, r in res.items()])
    return save("scale", res)


# ── 3. 늦게 온 구독자 ────────────────────────────────────────────────────
def late():
    """메시지 100개를 결제팀이 모두 처리한 뒤, 같은 메시지가 필요한 분석팀이 나중에 접속합니다."""
    msgs = [{"id": i, "key": f"k{i % 6}", "ms": 1} for i in range(100)]

    def run(kind):
        topic = new_topic(kind)
        a = Workers(kind, topic, "결제팀").start(1); send(kind, topic, msgs)
        a.until(lambda: len(a.done()) >= 100, 20); time.sleep(0.5)
        b = Workers(kind, topic, "분석팀").start(1)
        b.until(lambda: len(b.done()) >= 100, 6)
        r = {"first": len(a.done()), "late": len(b.done())}; a.stop(); b.stop()
        return kind, r
    with ThreadPoolExecutor(4) as ex: res = dict(ex.map(run, ["kafka", "rabbit", "stream", "pubsub"]))
    table(["시스템", "결제팀이 받은 수", "나중에 온 분석팀이 받은 수"], [(NAMES[k], r["first"], r["late"]) for k, r in res.items()])
    return save("late", res)


# ── 4. 컨슈머 강제 종료 ──────────────────────────────────────────────────
def crash():
    """컨슈머 3개 중 C1이 메시지를 처리하는 도중에 kill -9로 죽입니다. 설정은 기본값이고, 카프카만 6초로 줄인 것도 함께 봅니다.
    C1이 들고 있던 메시지를 다른 컨슈머가 다시 시작하기까지 걸린 시간을 잽니다."""
    msgs = [{"id": i, "key": "k", "ms": 200} for i in range(60)]

    def run(name):
        kind = name.split("-")[0]; topic = new_topic(kind)
        w = Workers(kind, topic, env={"SESSION_MS": "6000"} if name == "kafka-6s" else {}).start(3)
        send(kind, topic, msgs, partition=lambda m: m["id"] % 3)
        def busy():
            mine = [e for e in list(w.ev) if e["w"] == "C1" and e["ev"] in ("start", "done")]
            return len(mine) >= 7 and mine[-1]["ev"] == "start"
        w.until(busy, 20); time.sleep(0.05); held = [e for e in w.started() if e["w"] == "C1"][-1]["id"]
        t_kill = w.kill("C1")
        again = lambda: [e for e in w.started() if e["id"] == held and e["w"] != "C1"]
        extra = {}
        if kind == "stream":                               # 자동으로 넘어가지 않는지 20초 지켜본 뒤 직접 넘김
            w.until(again, 20)
            extra["auto"] = bool(again())
            extra["pending"] = rds.xpending(topic, w.group)["pending"]
            claimed = rds.xautoclaim(topic, w.group, "C2", min_idle_time=10_000)[1]
            extra["claimed_by_hand"] = [json.loads(f["m"])["id"] for _, f in claimed]
        else:
            w.until(again, 90)
        w.until(lambda: len({e["id"] for e in w.done()}) >= 60, 5 if kind == "stream" else 20); w.stop()
        done = Counter(e["id"] for e in w.done())
        return name, {"held": held, "wait": round(again()[0]["t"] - t_kill, 3) if again() else None,
                      "unique_done": len(done), "started_twice": [i for i, n in Counter(e["id"] for e in w.started()).items() if n > 1],
                      "redelivered_flag": [e["id"] for e in w.started() if e.get("re")], **extra,
                      "events": [{**e, "t": round(e["t"] - t_kill, 3)} for e in sorted(w.ev, key=lambda e: e["t"])]}
    with ThreadPoolExecutor(5) as ex: res = dict(ex.map(run, ["kafka", "kafka-6s", "share", "rabbit", "stream"]))
    table(["시스템", "다시 시작하기까지", "완료", "두 번 시작한 메시지"],
          [(NAMES[k], f"{r['wait']}초" if r["wait"] is not None else "자동으로는 안 넘어감", r["unique_done"], r["started_twice"]) for k, r in res.items()])
    return save("crash", res)


# ── 5. 브로커 강제 종료 (카프카 복제) ────────────────────────────────────
def controller():
    """브로커 3대 중 클러스터를 관리하는 컨트롤러 역할을 맡은 노드 번호."""
    out = subprocess.run(["docker", "exec", "kafka1", "/opt/kafka/bin/kafka-metadata-quorum.sh", "--bootstrap-server",
                          "kafka1:9092", "describe", "--status"], capture_output=True, text=True, check=True).stdout
    return int(out.split("LeaderId:")[1].split()[0])


def broker():
    """파티션 1개, 복제본 3개인 토픽에 초당 50개씩 20초 동안 보내다가, 5초 뒤 리더 브로커를 docker kill로 죽입니다.
    컨트롤러(클러스터 관리 역할)까지 맡은 브로커를 죽였을 때와, docker stop으로 정상 종료했을 때도 따로 잽니다."""
    res = {}
    for case, cmd in (("강제 종료", "kill"), ("컨트롤러 강제 종료", "kill"), ("정상 종료", "stop")):
        ctl = controller(); victim = ctl if case.startswith("컨트롤러") else ctl % 3 + 1
        rest = [n for n in (1, 2, 3) if n != victim]
        topic = f"broker-{uuid.uuid4().hex[:6]}"
        admin.create_topics([NewTopic(topic, 1, replica_assignment=[[victim, *rest]], config={"min.insync.replicas": "2"})])[topic].result(15)
        time.sleep(1.5)
        t0 = time.time(); acks, log, stop = {}, [], threading.Event()

        def watch():                                       # 리더와 ISR이 바뀌는 순간을 기록
            a = AdminClient({"bootstrap.servers": KAFKA, "log_level": 0})
            while not stop.is_set():
                try:
                    m = a.list_topics(topic, timeout=1).topics[topic].partitions[0]
                    now = [m.leader, sorted(m.isrs)]
                    if not log or log[-1][1:] != now: log.append([round(time.time() - t0, 2), *now])
                except Exception: pass
                time.sleep(0.1)
        th = threading.Thread(target=watch); th.start()
        p = Producer({"bootstrap.servers": KAFKA, "acks": "all", "enable.idempotence": True, "linger.ms": 0, "log_level": 0})
        killer = threading.Timer(5, lambda: subprocess.run(["docker", cmd, f"kafka{victim}"], check=True, stdout=subprocess.DEVNULL))
        killer.start()
        for i in range(1000):
            s = time.time() - t0
            p.produce(topic, str(i), callback=lambda e, m, i=i, s=s: acks.__setitem__(i, [round(s, 3), round(time.time() - t0, 3), str(e) if e else None]))
            p.poll(0); time.sleep(max(0, t0 + (i + 1) * 0.02 - time.time()))
        p.flush(30); killer.join()
        subprocess.run(["docker", "start", f"kafka{victim}"], check=True, stdout=subprocess.DEVNULL)
        c = Consumer({"bootstrap.servers": KAFKA, "group.id": "check", "enable.auto.commit": False, "log_level": 0})
        c.assign([TopicPartition(topic, 0, 0)]); got, end = [], time.time() + 15
        while len(got) < 1000 and time.time() < end:
            m = c.poll(0.5)
            if m and not m.error(): got.append(int(m.value()))
        end = time.time() + 30
        while (not log or len(log[-1][2]) < 3) and time.time() < end: time.sleep(0.3)
        stop.set(); th.join()
        t_ack = sorted(a[1] for a in acks.values()); gap = max(zip((b - a for a, b in zip(t_ack, t_ack[1:])), t_ack))
        res[case] = {"killed": victim, "leader_log": log, "acked": sum(a[2] is None for a in acks.values()), "read": len(got),
                     "unique": len(set(got)), "in_order": got == sorted(got), "write_stopped_sec": round(gap[0], 2),
                     "stopped_from": gap[1], "median_ack_ms": round(sorted(a[1] - a[0] for a in acks.values() if a[0] < 4)[90] * 1000, 1),
                     "ack_times": t_ack}
    table(["멈춘 방법", "저장 성공", "다시 읽은 수", "순서 유지", "쓰기가 멈춘 시간", "리더 기록"],
          [(f"{k} (kafka{r['killed']})", r["acked"], r["unique"], r["in_order"], f"{r['write_stopped_sec']}초", r["leader_log"]) for k, r in res.items()])
    return save("broker", res)


if __name__ == "__main__":
    for name in sys.argv[1:] or ["order", "scale", "late", "crash", "broker"]:
        print(f"\n===== {name}: {globals()[name].__doc__.strip()}"); globals()[name]()
