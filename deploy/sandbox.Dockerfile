# The scoring sandbox image for a real event. Build once on the organizer laptop (it needs the internet once, for the two base images):
#   docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .
# The server runs every submission in it with:
#   --network none --memory 256m (640m for Java and C, 1024m for C++) --cpus 1 --pids-limit 128 --cap-drop ALL --security-opt no-new-privileges
# Hidden tests only ever exist inside this container, copied in per run.
# C and C++ teams: the image holds gcc and g++; the judge is the pack's own testkit/judge.py, copied into each run.
# Java teams: the image also holds a JDK (copied from the Eclipse Temurin image) and the compiled Java test kit, the judge that
# compiles a team's classes and runs the tests.
FROM eclipse-temurin:21-jdk AS jdk

FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends g++ \
 && rm -rf /var/lib/apt/lists/* \
 && g++ --version
# Pinned to what CI proved, so rebuilding the image before an event cannot change a verdict.
RUN pip install --no-cache-dir pytest==9.2.0 pytest-timeout==2.4.0 pyflakes==4.1.0
COPY --from=jdk /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk PATH=/opt/java/openjdk/bin:$PATH
COPY challenge/langs/java/testkit /opt/amongus/javakit-src/testkit
RUN mkdir -p /opt/amongus/javakit \
 && javac --release 17 -nowarn -d /opt/amongus/javakit /opt/amongus/javakit-src/testkit/*.java \
 && java -version
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin sandbox \
 && mkdir -p /work \
 && chown sandbox:sandbox /work

WORKDIR /work
USER sandbox
