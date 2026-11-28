FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY audioreader/ ./audioreader/
COPY web/ ./web/

# Run as a non-root user, and keep written state somewhere writable.
RUN useradd -m -u 10001 reader \
 && mkdir -p /data/work /data/cache \
 && chown -R reader:reader /app /data
USER reader

ENV WORK_DIR=/data/work CACHE_DIR=/data/cache PORT=8080
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8080')+'/api/health',timeout=4)"

CMD ["sh", "-c", "uvicorn audioreader.server:app --host 0.0.0.0 --port ${PORT:-8080}"]
