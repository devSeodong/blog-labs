"""쇼핑몰(Java 17), 관리자(Java 8), 배치(Python)를 컨테이너로 띄우고 무엇이 나뉘고 무엇을 함께 쓰는지 잽니다.

python3 containers.py            # 전부
결과는 results/containers.json 에 저장합니다. Docker가 필요합니다.
"""
import json
import os
import pathlib
import platform
import statistics
import subprocess
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
APPS = {"shop": 18081, "admin": 18082, "batch": 18083}
web = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def sh(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def get(port, timeout=30):
    end = time.time() + timeout
    while True:
        try:
            return web.open(f"http://127.0.0.1:{port}/", timeout=1).read().decode().strip()
        except OSError:
            if time.time() > end:
                raise
            time.sleep(0.005)


def remove(*names):
    subprocess.run(["docker", "rm", "-f", *names], capture_output=True)


def build():
    # Java 8에서도 돌아가도록 컴파일한 같은 파일 하나를 두 이미지에 넣습니다.
    sh("javac", "--release", "8", "-Xlint:-options", "-d", str(HERE / "app"), str(HERE / "app/Server.java"))
    for name, version in (("shop", "17"), ("admin", "8")):
        sh("docker", "build", "-q", "-t", f"lab-{name}", "--build-arg", f"JAVA_VERSION={version}",
           "-f", str(HERE / "app/java.Dockerfile"), str(HERE / "app"))
    sh("docker", "build", "-q", "-t", "lab-batch", "-f", str(HERE / "app/batch.Dockerfile"), str(HERE / "app"))


def run(name, port, image=None):
    sh("docker", "run", "-d", "--name", name, "--memory", "300m", "-e",
       "APP_NAME=" + {"shop": "쇼핑몰", "admin": "관리자"}.get(name, name),
       "-p", f"127.0.0.1:{port}:8080", image or f"lab-{name}")


def main():
    build()
    remove(*APPS)
    result = {"host": {"kernel": platform.release(),
                       "processes": sum(d.isdigit() for d in os.listdir("/proc")),
                       "mem_total_mb": int(open("/proc/meminfo").readline().split()[1]) // 1024}}

    for name, port in APPS.items():
        run(name, port)
    result["answers"] = {name: get(port) for name, port in APPS.items()}
    result["answers"]["batch"] = json.loads(result["answers"]["batch"])
    result["kernel_in_container"] = {n: sh("docker", "exec", n, "uname", "-r") for n in APPS}
    result["os_in_container"] = {n: sh("docker", "exec", n, "sh", "-c", ". /etc/os-release; echo $PRETTY_NAME") for n in APPS}
    time.sleep(2)
    result["memory"] = {n: sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", n) for n in APPS}

    # 한 컨테이너를 강제로 종료해도 나머지가 응답하는지
    sh("docker", "kill", "batch")
    result["after_batch_kill"] = {n: get(APPS[n]) for n in ("shop", "admin")}
    remove(*APPS)

    # 켜는 데 걸리는 시간: docker run부터 첫 응답까지
    times = []
    for _ in range(10):
        start = time.time()
        run("batch", APPS["batch"])
        get(APPS["batch"])
        times.append(round(time.time() - start, 3))
        remove("batch")
    result["start_seconds"] = {"runs": times, "median": round(statistics.median(times), 3)}

    # 이미지 층을 얼마나 함께 쓰는지
    layers = {n: json.loads(sh("docker", "inspect", "-f", "{{json .RootFS.Layers}}", f"lab-{n}")) for n in APPS}
    result["layers"] = {n: len(v) for n, v in layers.items()}
    result["shared_layers_shop_admin"] = len(set(layers["shop"]) & set(layers["admin"]))
    result["images"] = sh("docker", "images", "--format", "{{.Repository}} {{.Size}}").splitlines()

    # 같은 이미지로 10개를 띄울 때 디스크가 얼마나 늘어나는지
    names = [f"copy{i}" for i in range(10)]
    remove(*names)
    for i, name in enumerate(names):
        run(name, 18100 + i, "lab-batch")
    for i in range(10):
        get(18100 + i)
    result["ten_copies_size"] = sh("docker", "ps", "-s", "--format", "{{.Names}} {{.Size}}").splitlines()
    remove(*names)

    out = HERE / "results/containers.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
