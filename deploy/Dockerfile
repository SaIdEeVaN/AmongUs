# Hosted demo image (Render free tier, or anywhere that runs a container).
# It runs the LITE demo: bots call the game directly, no git, no pytest, and NO code is executed.
# Client uploads and wildcard patches are refused, so the public URL has no remote-code-execution surface.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/server
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server ./server
COPY sim ./sim
COPY pack ./pack
COPY portal/dist ./portal/dist

RUN useradd --create-home demo && mkdir -p /data && chown demo /data
USER demo

ENV AMONGUS_DATA=/data AMONGUS_PACK=/app/pack AMONGUS_UI=/app/portal/dist AMONGUS_LITE=1 AMONGUS_PUBLIC=1
EXPOSE 8000

# A fresh event starts about every 14 minutes: 60 teams, one round in 2 minutes (scale 15).
CMD ["sh", "-c", "python -m amongus demo --lite --loop --dwell 60 --teams 60 --scale 15 --host 0.0.0.0 --port ${PORT:-8000} --data /data --pack /app/pack"]
