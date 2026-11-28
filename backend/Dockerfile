FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
# Optional few-shot (IRIS Vector Search): local embeddings via sentence-transformers.
# FEWSHOT=1 (e.g. in the server's .env) installs CPU-only torch (~1 GB instead of ~5 GB CUDA build);
# the e5 model (~2 GB) is downloaded on first use into the app-data volume (HF_HOME).
ARG FEWSHOT=0
COPY backend/requirements-fewshot.txt /app/backend/requirements-fewshot.txt
RUN if [ "$FEWSHOT" = "1" ]; then \
      pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch && \
      pip install --no-cache-dir -r /app/backend/requirements-fewshot.txt; \
    fi
COPY src /app/src
COPY backend /app/backend
COPY scripts /app/scripts
COPY dataset /app/dataset
ENV PYTHONPATH=/app/backend:/app/src DATA_DIR=/app/data HF_HOME=/app/data/hf-cache
WORKDIR /app/backend
EXPOSE 8000
# seeds demo data on first start (empty store: full demo for memory, accounts only for
# IRIS – real patients come from IRIS FHIR), builds the few-shot index in IRIS in the background
# when it is empty (FEWSHOT=1 image + IRIS only, scripts/ensure_fewshot_index.py), then serves the API
CMD ["sh", "-c", "python /app/scripts/seed_if_empty.py && (python /app/scripts/ensure_fewshot_index.py &) && exec uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000"]
