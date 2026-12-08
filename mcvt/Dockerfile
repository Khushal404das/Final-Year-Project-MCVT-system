# MCVT (Agent Based Vision-Mixer) - AI engine + web dashboard + WebSocket hub in one container.
# Reads the university cameras from MediaMTX (see docker-compose.yml and docker/.env.example).
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OPENCV_FFMPEG_CAPTURE_OPTIONS="rtsp_transport;tcp"

# PHP 8.2 (web app + hub, needs pdo_sqlite), FFmpeg (journey videos), DejaVu font (clip labels), OpenCV runtime libraries
RUN apt-get update \
 && apt-get install -y --no-install-recommends php-cli php-sqlite3 ffmpeg fonts-dejavu-core curl libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU build of PyTorch first (much smaller than the CUDA build), then the project's packages
COPY requirements.txt .
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision \
 && pip install -r requirements.txt

COPY . .
RUN chmod +x docker/entrypoint.sh && mkdir -p storage

# 8081 = web dashboard, 8090 = WebSocket hub (live video to the browser)
EXPOSE 8081 8090

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8081/login.php >/dev/null || exit 1

ENTRYPOINT ["/app/docker/entrypoint.sh"]
