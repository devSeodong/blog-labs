"""MCP 서버를 대신 실행하면서, 오가는 JSON을 한 줄도 바꾸지 않고 wire.jsonl에 적어 두는 중계기."""
import json, subprocess, sys, threading
p = subprocess.Popen([sys.executable, sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
log = open("wire.jsonl", "a", encoding="utf-8")
def pump(src, dst, who):
    for line in iter(src.readline, b""):
        log.write(json.dumps({"server": sys.argv[1], "from": who, "msg": json.loads(line)}, ensure_ascii=False) + "\n"); log.flush()
        dst.write(line); dst.flush()
    try: dst.close()
    except OSError: pass
threading.Thread(target=pump, args=(sys.stdin.buffer, p.stdin, "host"), daemon=True).start()
pump(p.stdout, sys.stdout.buffer, "server")
