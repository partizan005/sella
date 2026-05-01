FROM python:3.11-slim
WORKDIR /app
COPY bot/ .
RUN pip install --upgrade pip && pip install aiogram pydantic supabase httpx aiohttp
CMD python bot.py & python api.py