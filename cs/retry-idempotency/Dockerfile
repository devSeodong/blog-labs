FROM python:3.13-slim
RUN pip install --no-cache-dir pymysql==1.2.4
COPY server.py net.py /app/
# 서버가 죽으면 바로 다시 켭니다
CMD ["sh", "-c", "while true; do python /app/server.py; done"]
