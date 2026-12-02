FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY server/requirements.txt /app/server/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/server/requirements.txt \
    && groupadd --system ogk \
    && useradd --system --gid ogk --home-dir /nonexistent ogk \
    && mkdir -p /data /backups \
    && chown ogk:ogk /data /backups

COPY contracts /app/contracts
COPY server /app/server

USER ogk
EXPOSE 8000

CMD ["sh", "-c", "python -m alembic -c server/alembic.ini upgrade head && python -m uvicorn server.app.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log"]
