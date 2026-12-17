# P-02 ML image: the trainer worker (default command) and the price estimation service (p02_predictor.py).
FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir catboost==1.2.8 numpy scipy
WORKDIR /app
COPY scripts/p02_v2_train.py scripts/p02_trainer.py scripts/p02_predictor.py scripts/p02_v2_dataset.sql /app/
ENV PYTHONUNBUFFERED=1 MODELS_DIR=/models
CMD ["python", "-B", "/app/p02_trainer.py"]
