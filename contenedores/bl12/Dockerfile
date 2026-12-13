FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/bl12
COPY server.py /srv/bl12/server.py
USER 10001:10001
EXPOSE 8088
CMD ["python3", "-B", "/srv/bl12/server.py"]
