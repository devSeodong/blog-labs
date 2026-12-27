"""코드를 한 줄 고친 뒤 새 이미지를 저장소에 올릴 때, 실제로 올라가는 층이 몇 개인지 확인합니다.

python3 push.py    # containers.py를 먼저 실행해 이미지를 만들어 둡니다
"""
import json
import pathlib
import subprocess

import containers

HERE = pathlib.Path(__file__).resolve().parent
JAVA = HERE / "app/Server.java"
REPO = "localhost:5055/shop"


def push(tag):
    containers.sh("docker", "tag", "lab-shop", f"{REPO}:{tag}")
    # 화면이 아니라 파이프로 받으면 층마다 마지막 상태가 한 줄씩 나옵니다.
    lines = containers.sh("docker", "push", f"{REPO}:{tag}").splitlines()
    return {"pushed": sum(l.endswith(": Pushed") for l in lines),
            "already_exists": sum(l.endswith("already exists") for l in lines), "log": lines}


containers.remove("lab-registry")
containers.sh("docker", "run", "-d", "--name", "lab-registry", "-p", "127.0.0.1:5055:5000", "registry:2")
original = JAVA.read_text()
try:
    containers.build()
    first = push("v1")
    JAVA.write_text(original.replace('" · Java "', '" 새 버전 · Java "'))
    containers.build()
    second = push("v2")
finally:
    JAVA.write_text(original)
    containers.build()
    containers.remove("lab-registry")
sizes = containers.sh("docker", "history", "lab-shop", "--format", "{{.Size}} {{.CreatedBy}}").splitlines()
result = {"first": first, "second": second, "layer_sizes": [s for s in sizes if not s.startswith("0B")]}
(HERE / "results/push.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False, indent=2))
