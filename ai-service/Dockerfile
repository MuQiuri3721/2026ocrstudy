FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-ml.txt ./
RUN pip install --retries 10 --timeout 120 -r requirements.txt -r requirements-ml.txt

COPY app ./app
COPY models ./models

ENV EMBEDDING_MODEL_PATH=/app/models/bge-small-zh-v1.5/model.onnx \
    EMBEDDING_TOKENIZER_PATH=/app/models/bge-small-zh-v1.5/tokenizer.json

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
