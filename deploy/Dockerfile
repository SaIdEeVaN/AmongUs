# Stage 1: Build consolidated root React + Vite frontend (offline Monaco + fonts + WebP assets)
FROM node:22-slim AS ui

WORKDIR /ui
COPY package.json package-lock.json index.html tsconfig.json tsconfig.app.json tsconfig.node.json vite.config.ts ./
COPY src ./src
COPY public ./public
RUN npm ci && npm run build

# Stage 2: Hosted showcase image serving built frontend + FastAPI backend
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/server
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server ./server
COPY sim ./sim
COPY pack ./pack
COPY --from=ui /ui/dist ./dist

RUN useradd --create-home demo && mkdir -p /data && chown demo /data
USER demo

ENV AMONGUS_DATA=/data AMONGUS_PACK=/app/pack AMONGUS_UI=/app/dist AMONGUS_LITE=1 AMONGUS_PUBLIC=1 \
    AMONGUS_TRUST_PROXY=1
EXPOSE 8000

CMD ["sh", "-c", "python -m amongus demo --lite --loop --dwell 60 --teams 70 --scale 1 --host 0.0.0.0 --port ${PORT:-8000} --data /data --pack /app/pack"]
