FROM python:3.13-slim AS builder
WORKDIR /install
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install/deps -r requirements.txt

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd -m -u 10001 app && mkdir -p /data/videos /data/secrets /app && chown -R app:app /data /app
COPY --from=builder /install/deps /usr/local
WORKDIR /app
COPY --chown=app:app . .
USER app
EXPOSE 8000
CMD ["python", "bootstrap.py"]
