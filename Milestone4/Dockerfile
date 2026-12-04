# FranchiseOps AI. Default build = AI mode OFF (CPU only, no models, ~1 GB image).
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 TZ=Asia/Kolkata
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt requirements-ai.txt ./
ARG INSTALL_AI=0
RUN pip install -r requirements.txt && if [ "$INSTALL_AI" = "1" ]; then pip install -r requirements-ai.txt; fi
COPY app/ /app/
COPY entrypoint.sh /entrypoint.sh
# files written on Windows get CRLF line endings: strip them so the script runs
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh && mkdir -p /data /kb
ENV APP_KIND=Franchise APP_DATA_DIR=/data KB_DRIVE_DIR=/kb AI_MODE=off USE_PROPHET=0 HF_HUB_ENABLE_HF_TRANSFER=1
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=20s --timeout=5s --start-period=60s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)" || exit 1
ENTRYPOINT ["/entrypoint.sh"]
