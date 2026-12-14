# syntax=docker/dockerfile:1.7
# ---------- Stage 1: build wheels ----------
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---------- Stage 2: compile check (fails the build on syntax errors) ----------
FROM builder AS compile
COPY app ./app
COPY seeds ./seeds
COPY wsgi.py .
RUN python -m compileall -q app seeds wsgi.py

# ---------- Stage 3: runtime ----------
FROM python:3.12-slim AS runtime
ARG APP_VERSION=dev
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    MEDIA_ROOT=/data/media PRIVATE_ROOT=/data/private \
    PORT=8000 WEB_CONCURRENCY=3 WEB_THREADS=8
LABEL org.opencontainers.image.title="hoveriq-website" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.source="https://github.com/hoveriq/hoveriq-website"

RUN apt-get update && apt-get install -y --no-install-recommends curl tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app \
    && mkdir -p /data/media /data/private /app && chown -R app:app /data /app

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

WORKDIR /app
COPY --chown=app:app --from=compile /build/app ./app
COPY --chown=app:app --from=compile /build/seeds ./seeds
COPY --chown=app:app --from=compile /build/wsgi.py ./wsgi.py
COPY --chown=app:app docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

USER app
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD curl -fsS http://localhost:${PORT}/healthz || exit 1
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
CMD ["web"]
