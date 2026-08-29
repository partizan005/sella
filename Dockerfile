FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8080
ENV DZ_RUNTIME_TARGET=api

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN python -m pip install --no-cache-dir --upgrade pip setuptools wheel \
    && python -m pip install --no-cache-dir -r /app/requirements.txt \
    && groupadd --system dz \
    && useradd --system --gid dz --home-dir /app --shell /usr/sbin/nologin dz

COPY --chown=dz:dz bot /app/bot

WORKDIR /app/bot
USER dz

EXPOSE 8080

CMD ["python", "runtime_entrypoint.py"]
