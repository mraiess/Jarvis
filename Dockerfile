FROM node:24-alpine AS web
WORKDIR /build
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/tsconfig.json apps/web/vite.config.js apps/web/index.html ./
COPY apps/web/src ./src
COPY apps/web/public ./public
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY apps/api apps/api
COPY --from=web /build/dist apps/web/dist
RUN useradd --create-home jarvis && mkdir /data && chown jarvis /data
ENV PYTHONPATH=/app/apps/api JARVIS_DB=/data/jarvis.sqlite JARVIS_KEY_DIR=/data/.vault
USER jarvis
CMD ["/app/.venv/bin/uvicorn","jarvis.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","4"]
