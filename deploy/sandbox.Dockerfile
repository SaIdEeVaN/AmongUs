# The scoring sandbox image for a real event. Build once on the organizer laptop:
#   docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .
# The server runs every submission in it with:
#   --network none --memory 256m --cpus 1 --pids-limit 128 --cap-drop ALL --security-opt no-new-privileges
# Hidden tests only ever exist inside this container, copied in per run.
FROM python:3.12-slim
RUN pip install --no-cache-dir pytest pytest-timeout pyflakes
WORKDIR /work
