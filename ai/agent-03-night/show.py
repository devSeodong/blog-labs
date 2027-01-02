"""작업자를 켜고, 중간에 강제 종료하고, 다시 켜는 과정을 터미널에 보여 줍니다.
python show.py [처음부터|이어서]
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

how = sys.argv[1] if len(sys.argv) > 1 else "이어서"
folder = Path("_run") / "show"
shutil.rmtree(folder, ignore_errors=True)
folder.mkdir(parents=True)
log = folder / "calls.log"
count = lambda: len(log.read_text().split()) if log.exists() else 0

print(f"할 일  문서 20개 요약하기 ({how})\n", flush=True)
for n, limit in enumerate((0.42, 0.33, None), 1):
    before = count()
    p = subprocess.Popen([sys.executable, "worker.py", str(folder), how])
    try:
        p.wait(limit)
        end = "정상 종료"
    except subprocess.TimeoutExpired:
        p.kill()
        end = f"강제 종료 (코드 {p.wait()})"
    lines = log.read_text().split()[before:]
    state = folder / "state.json"
    saved = len(json.loads(state.read_text())) if state.exists() else 0
    print(f"{n}번째 실행  문서 {lines[0]:>2}번부터 {lines[-1]:>2}번까지 · AI 호출 {len(lines):>2}번 · {end}", flush=True)
    print(f"            저장된 문서 {saved}개\n" if how == "이어서" else "            저장하지 않음\n", flush=True)
    if end == "정상 종료":
        break
    time.sleep(0.5)
print(f"결과  문서 {len(json.loads((folder / 'report.json').read_text()))}개 완료 · AI 호출 모두 {count()}번", flush=True)
