"""아주 작은 MCP 호스트. 서버에서 도구 목록을 받아 모델에게 보여 주고, 모델이 부르면 해당 서버에 전달합니다.
실행: python3 host.py "질문" server.py [weather_server.py ...]"""
import asyncio, json, sys, urllib.request
from contextlib import AsyncExitStack
from mcp import Client
from mcp.client.stdio import StdioServerParameters

def ask_model(messages, tools):
    body = {"model": "qwen2.5:7b", "messages": messages, "tools": tools, "stream": False, "options": {"temperature": 0, "seed": 42}}
    rq = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(rq).read())["message"]

async def main(question, servers):
    async with AsyncExitStack() as stack:
        tools, owner = [], {}
        for path in servers:                                  # 1) 서버마다 연결하고 도구 목록을 받는다
            c = await stack.enter_async_context(Client(StdioServerParameters(command=sys.executable, args=["tee.py", path])))
            for t in (await c.list_tools()).tools:
                owner[t.name] = c
                tools.append({"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}})
        print("도구:", list(owner))
        messages = [{"role": "system", "content": "오늘은 2026년 12월 22일입니다. 한국어로 짧게 답하세요."}, {"role": "user", "content": question}]
        for _ in range(5):                                    # 2) 도구 호출 루프
            msg = ask_model(messages, tools); messages.append(msg)
            if not msg.get("tool_calls"): break
            for call in msg["tool_calls"]:
                f = call["function"]; print("호출:", f["name"], json.dumps(f["arguments"], ensure_ascii=False))
                r = await owner[f["name"]].call_tool(f["name"], f["arguments"])   # 3) 그 도구를 가진 서버에 전달
                text = "\n".join(x.text for x in r.content); print("결과:", text)
                messages.append({"role": "tool", "tool_name": f["name"], "content": text})
        print("답변:", messages[-1]["content"])

asyncio.run(main(sys.argv[1], sys.argv[2:]))
