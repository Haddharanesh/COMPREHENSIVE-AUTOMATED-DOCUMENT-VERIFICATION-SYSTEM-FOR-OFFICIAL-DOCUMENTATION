# Dokploy / single-container production image
# Build type in Dokploy: Dockerfile (NOT Nixpacks)

FROM node:22-bookworm AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
ENV NEXT_PUBLIC_API_URL=
ENV BACKEND_URL=http://127.0.0.1:8000
RUN npm run build

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0 \
    BACKEND_URL=http://127.0.0.1:8000 \
    CORS_ORIGINS=https://analysis.hadcreation.in \
    EASYOCR_MODULE_PATH=/opt/easyocr \
    OMP_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    TORCH_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    gnupg \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements-ml.txt ./backend/
RUN pip install --upgrade pip \
    && pip install -r backend/requirements.txt \
    && python -c "import easyocr; easyocr.Reader(['en'], gpu=False, verbose=False, model_storage_directory='/opt/easyocr/model')" \
    && test -n "$(find /opt/easyocr/model -name '*.pth' -print -quit)"

COPY backend/ ./backend/
COPY --from=frontend-build /frontend/.next/standalone ./frontend/
COPY --from=frontend-build /frontend/.next/static ./frontend/.next/static
COPY --from=frontend-build /frontend/public ./frontend/public
COPY scripts/start-production.sh /start-production.sh

RUN chmod +x /start-production.sh \
    && mkdir -p /app/backend/storage/uploads \
       /app/backend/storage/processed \
       /app/backend/storage/reports \
       /app/backend/trained_models \
    && cd /app/backend \
    && python -m app.ml.train_risk_classifier --synthetic --output-dir /app/backend/trained_models

EXPOSE 3000 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=5 \
  CMD curl -fsS http://127.0.0.1:3000/ || exit 1

CMD ["/start-production.sh"]
