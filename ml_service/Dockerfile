FROM python:3.11-slim

WORKDIR /service

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY ml_service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY ml/services /ml/services
COPY ml/preprocessing /ml/preprocessing
COPY ml/lda_model /ml/lda_model
COPY ml_service/app ./app

EXPOSE 8001

# Single worker: BERT + LDA use ~1.5-2 GB RAM per process (ADR-001).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
