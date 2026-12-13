FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

RUN useradd --create-home appuser && mkdir -p /data && chown appuser /data
USER appuser
ENV D2L_DB_PATH=/data/d2l.sqlite3

EXPOSE 8000
CMD ["d2l", "serve", "--host", "0.0.0.0", "--port", "8000"]
