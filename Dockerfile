FROM python:3.11-slim
WORKDIR /app
COPY bot/requirements.txt .
COPY bot/requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
CMD python bot.py & python api.py