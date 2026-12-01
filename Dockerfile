# Macro Terminal - container image (Cloud Run, Fly.io, Render, a VPS, or local Docker)
#   docker build -t macro-terminal .
#   docker run -p 8501:8501 -v "$PWD/data:/app/data" -e ANTHROPIC_API_KEY=... macro-terminal
# Mount data/ as a volume so your journal, progress database and last-known-good cache survive restarts.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8501
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home app && mkdir -p data/cache && chown -R app:app /app
USER app

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\",\"8501\")}/_stcore/health', timeout=4)"

CMD ["sh", "-c", "streamlit run app.py --server.address=0.0.0.0 --server.port=${PORT}"]
