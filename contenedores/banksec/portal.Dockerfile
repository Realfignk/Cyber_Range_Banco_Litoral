FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-portal.txt .
RUN --mount=type=bind,from=paquetes,target=/wheels \
    pip install --no-cache-dir --no-index --find-links=/wheels -r requirements-portal.txt
COPY --chown=10001:10001 --from=portal / /app/
USER 10001:10001
EXPOSE 8000
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=2", "--worker-tmp-dir=/tmp", "--access-logfile=-", "app:app"]
