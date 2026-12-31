"""주문을 여러 컨테이너로 나눠 주는 Nginx와 주문 컨테이너를 켜는 함수입니다."""
from common import HERE, sh, wait_ok

NAMES = ["order-1", "order-2", "order-3"]
URL = "http://127.0.0.1:18310/"
CONF = HERE / "nginx.generated.conf"


def write_config(names, reload=True):
    servers = "\n".join(f"  server {n}:8080;" for n in names)
    CONF.write_text(f"upstream order {{\n{servers}\n}}\nserver {{\n  listen 80;\n  location / {{ proxy_pass http://order; }}\n}}\n")
    if reload:
        sh("docker", "exec", "front", "nginx", "-s", "reload")


def start_order(name, version="v1", warmup=0, broken=False, wait=True):
    """컨테이너 안에서 주문을 실제로 받을 수 있을 때까지 기다립니다."""
    sh("docker", "run", "-d", "--name", name, "--network", "lab-net", "-e", f"VERSION={version}",
       "-e", f"WARMUP={warmup}", "-e", f"BROKEN={int(broken)}", "lab-order")
    if wait:
        ip = sh("docker", "inspect", "-f", '{{(index .NetworkSettings.Networks "lab-net").IPAddress}}', name)
        wait_ok(f"http://{ip}:8080/", timeout=8)


def start_proxy(names):
    write_config(names, reload=False)
    sh("docker", "run", "-d", "--name", "front", "--network", "lab-net", "-p", "127.0.0.1:18310:80",
       "-v", f"{CONF}:/etc/nginx/conf.d/default.conf:ro", "nginx:alpine")
    wait_ok(URL)
