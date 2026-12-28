#!/bin/bash
# 서버 세 개를 켠다. 사용법: start.sh <llama-server 경로> <모델 폴더>
S=$1; M=$2
$S -m $M/Qwen3.5-4B-Q4_K_M.gguf -c 12288 -np 1 -t 4 --jinja --cache-ram 0 --port 8101 > /tmp/chat.log 2>&1 &
$S -m $M/bge-m3-Q8_0.gguf --embeddings --pooling cls -c 8192 -b 8192 -ub 8192 -t 4 --port 8102 > /tmp/embed.log 2>&1 &
$S -m $M/bge-reranker-v2-m3-Q8_0.gguf --rerank -c 8192 -b 8192 -ub 8192 -t 4 --port 8103 > /tmp/rerank.log 2>&1 &
for p in 8101 8102 8103; do until curl -s localhost:$p/health | grep -q ok; do sleep 1; done; done; echo ready
