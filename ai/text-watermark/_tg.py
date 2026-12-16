"""OpenAI가 공개한 textGrain 참조 구현(textgrain.py)을 불러옵니다.
먼저 이 폴더에서  git clone https://github.com/openai/textgrain.git  을 실행해 두거나,
다른 곳에 받아 두었다면 TEXTGRAIN 환경 변수에 textgrain.py 경로를 넣어 주세요."""
import importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
path = os.environ.get("TEXTGRAIN", os.path.join(HERE, "textgrain", "textgrain.py"))
if not os.path.exists(path):
    sys.exit(f"textgrain.py를 찾을 수 없습니다: {path}\n이 폴더에서 git clone https://github.com/openai/textgrain.git 을 먼저 실행하세요.")
spec = importlib.util.spec_from_file_location("textgrain", path)
tg = importlib.util.module_from_spec(spec)
sys.modules["textgrain"] = tg
spec.loader.exec_module(tg)
