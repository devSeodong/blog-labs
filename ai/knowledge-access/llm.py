"""llama.cpp 서버 세 개(언어 모델, 임베딩, 리랭커)를 부르는 함수"""
import json
import urllib.request

import numpy as np

CHAT, EMBED, RERANK = "http://127.0.0.1:8101", "http://127.0.0.1:8102", "http://127.0.0.1:8103"


def post(url, body):
    r = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=900).read())


class Meter:
    """질문 하나에 든 호출 수, 토큰, 시간을 모은다. 시간은 서버가 잰 값(ms)이다."""

    def __init__(self):
        self.calls = self.tok_in = self.tok_cached = self.tok_out = 0
        self.ms = self.first_ms = 0.0   # first_ms: 마지막 답의 첫 글자가 나오기까지

    def chat(self, system, user, max_tokens=160, cache=False, schema=None):
        msgs = user if isinstance(user, list) else [{"role": "user", "content": user}]
        body = dict(messages=[{"role": "system", "content": system}] + msgs, temperature=0, seed=42, max_tokens=max_tokens,
                    cache_prompt=cache, chat_template_kwargs={"enable_thinking": False})
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "o", "schema": schema}}
        r = post(CHAT + "/v1/chat/completions", body)
        t = r["timings"]
        self.calls += 1
        self.tok_in += t["prompt_n"]
        self.tok_cached += max(0, t.get("cache_n", 0))
        self.tok_out += t["predicted_n"]
        self.first_ms = self.ms + t["prompt_ms"]
        self.ms += t["prompt_ms"] + t["predicted_ms"]
        return r["choices"][0]["message"]["content"].strip()

    def as_dict(self):
        return dict(calls=self.calls, tok_in=self.tok_in, tok_cached=self.tok_cached, tok_out=self.tok_out,
                    first_s=round(self.first_ms / 1000, 2), total_s=round(self.ms / 1000, 2))


def embed(texts):
    out = []
    for i in range(0, len(texts), 16):
        r = post(EMBED + "/v1/embeddings", {"input": texts[i:i + 16]})
        out += [d["embedding"] for d in sorted(r["data"], key=lambda d: d["index"])]
    v = np.array(out)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def rerank(q, texts):
    r = post(RERANK + "/v1/rerank", {"query": q, "documents": texts})
    s = np.zeros(len(texts))
    for x in r["results"]:
        s[x["index"]] = x["relevance_score"]
    return s
