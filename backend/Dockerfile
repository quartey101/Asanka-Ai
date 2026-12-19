FROM python:3.14-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends flac && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY migrations migrations
COPY alembic.ini .
USER 10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--no-access-log"]
