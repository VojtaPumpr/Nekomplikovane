FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY src /app/src
COPY backend /app/backend
COPY scripts /app/scripts
COPY dataset /app/dataset
ENV PYTHONPATH=/app/backend:/app/src DATA_DIR=/app/data
WORKDIR /app/backend
EXPOSE 8000
# seeds demo data on first start (empty store), then serves the API
CMD ["sh", "-c", "[ -f /app/data/store/app.json ] || python /app/scripts/seed_demo.py --keep; exec uvicorn --factory app.main:create_app --host 0.0.0.0 --port 8000"]
