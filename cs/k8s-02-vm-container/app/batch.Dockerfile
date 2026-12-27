FROM python:3.12-slim
WORKDIR /app
COPY batch.py .
CMD ["python3", "batch.py"]
