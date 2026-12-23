"""컨슈머 프로세스 하나. 어떤 시스템이든 같은 형식의 JSON 줄을 출력합니다.

python worker.py <kafka|share|rabbit|stream|pubsub> <토픽/큐 이름> <그룹> <컨슈머 이름>

메시지 하나를 받으면 메시지에 적힌 ms만큼 일한 뒤(sleep) 처리 완료를 알립니다.
모두 "처리한 다음에 완료 표시"를 하고, 한 번에 하나씩만 처리합니다.
"""
import json, os, sys, time, warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)

KAFKA = "localhost:19092,localhost:29092,localhost:39092"
kind, topic, group, me = sys.argv[1:5]


def say(ev, **kw):
    print(json.dumps({"t": time.time(), "w": me, "ev": ev, **kw}), flush=True)


def work(raw, **where):
    m = json.loads(raw)
    say("start", id=m["id"], key=m["key"], **where)
    time.sleep(m["ms"] / 1000)
    return m["id"], m["key"]


def kafka():
    from confluent_kafka import Consumer
    c = Consumer({
        "bootstrap.servers": KAFKA, "group.id": group, "client.id": me,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,                       # 처리한 뒤에 직접 커밋
        "session.timeout.ms": int(os.environ.get("SESSION_MS", 45000)),   # 기본값 45초
        "partition.assignment.strategy": "cooperative-sticky",
    })

    def on_assign(cc, ps):
        cc.incremental_assign(ps)
        say("assign", add=[p.partition for p in ps])

    def on_revoke(cc, ps):
        say("revoke", drop=[p.partition for p in ps])
        cc.incremental_unassign(ps)

    c.subscribe([topic], on_assign=on_assign, on_revoke=on_revoke, on_lost=on_revoke)
    say("ready")
    while True:
        msg = c.poll(0.2)
        if msg is None or msg.error():
            continue
        at = {"p": msg.partition(), "o": msg.offset()}
        i, k = work(msg.value(), **at)
        c.commit(message=msg, asynchronous=False)
        say("done", id=i, key=k, **at)


def share():
    """카프카 4.2에서 정식 기능이 된 셰어 그룹. 파티션을 나눠 갖지 않고 메시지를 나눠 갖습니다."""
    from confluent_kafka import ShareConsumer
    c = ShareConsumer({
        "bootstrap.servers": KAFKA, "group.id": group, "client.id": me,
        "share.acknowledgement.mode": "explicit",          # 처리한 뒤에 직접 완료 표시
        "max.poll.records": 1,
    })
    c.subscribe([topic])
    say("ready")
    while True:
        for msg in c.poll(0.2) or []:
            if msg.error():
                continue
            at = {"p": msg.partition(), "o": msg.offset()}
            i, k = work(msg.value(), **at)
            c.acknowledge(msg)
            c.commit_sync()
            say("done", id=i, key=k, **at)


def rabbit():
    import pika
    ch = pika.BlockingConnection(pika.ConnectionParameters("localhost")).channel()
    ch.exchange_declare(topic, "fanout", durable=True)     # 익스체인지가 메시지를 받아 큐마다 복사해 줌
    ch.queue_declare(group, durable=True)                  # 큐는 그룹(팀)마다 하나
    ch.queue_bind(group, topic)
    ch.basic_qos(prefetch_count=1)                         # ack 전에는 다음 메시지를 받지 않음

    def on_message(ch, method, props, body):
        i, k = work(body, re=method.redelivered)
        ch.basic_ack(method.delivery_tag)
        say("done", id=i, key=k)

    ch.basic_consume(group, on_message)
    say("ready")
    ch.start_consuming()


def stream():
    import redis
    r = redis.Redis(decode_responses=True)
    try:
        r.xgroup_create(topic, group, id="0", mkstream=True)
    except redis.ResponseError:
        pass                                               # 이미 있는 그룹
    say("ready")
    while True:
        for _, entries in r.xreadgroup(group, me, {topic: ">"}, count=1, block=200) or []:
            for eid, f in entries:
                i, k = work(f["m"])
                r.xack(topic, group, eid)
                say("done", id=i, key=k)


def pubsub():
    import redis
    s = redis.Redis(decode_responses=True).pubsub(ignore_subscribe_messages=True)
    s.subscribe(topic)
    s.get_message(timeout=1)
    say("ready")
    for m in s.listen():
        i, k = work(m["data"])
        say("done", id=i, key=k)


globals()[kind]()
