FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MODEL_DIR=/opt/models

# Outside /app, which docker-compose.yml covers with the source folder.
COPY scripts/fetch_models.py /tmp/
RUN python /tmp/fetch_models.py "$MODEL_DIR"

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir ".[ai]"

COPY . .

# Drop root: run the app as an unprivileged user so a container compromise is contained.
RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
