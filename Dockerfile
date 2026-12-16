# Multi-stage single-container production build for CourtForge TX Web Beta
# Stage 1: Build React + Three.js + Vite SPA
FROM node:22-alpine AS web-build
WORKDIR /app/v2/web
COPY v2/web/package.json v2/web/package-lock.json* ./
RUN npm ci
COPY v2/web/ ./
COPY v2/shared/ /app/v2/shared/
RUN npm run build

# Stage 2: Python 3.12 FastAPI + PyMuPDF + SQLite + built SPA
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CF2_DATABASE_URL=sqlite:////data/cf2.db \
    CF2_VAULT_DIR=/data/vault \
    CF2_PAYWALL_MODE=beta_earned \
    CF2_AUTH_REQUIRED=on \
    CF2_BINDER_PRICE_CENTS=4900 \
    PORT=8080

WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn[standard] sqlalchemy psycopg[binary] boto3 pydantic pydantic-settings python-dotenv httpx pymupdf python-multipart python-docx edge-tts

COPY v2/api/ /app/v2/api/
COPY v2/shared/ /app/v2/shared/
COPY landing/ /app/landing/
COPY --from=web-build /app/v2/web/dist /app/v2/web/dist

RUN mkdir -p /data/vault
EXPOSE 8080

WORKDIR /app/v2/api
CMD ["sh", "-c", "uvicorn cf2.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
