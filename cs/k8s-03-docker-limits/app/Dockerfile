FROM python:3.12-slim
WORKDIR /app
COPY order.py .
# 2초마다 주문을 하나 넣어 보고, 3번 연속 실패하면 unhealthy로 표시합니다.
HEALTHCHECK --interval=2s --timeout=1s --retries=3 \
  CMD python3 -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/', timeout=1)"
CMD ["python3", "order.py"]
