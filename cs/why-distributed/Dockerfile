FROM python:3.13-slim
RUN pip install --no-cache-dir pymysql==1.2.4 redis==8.2.1
COPY server.py /server.py
CMD ["python", "/server.py"]
